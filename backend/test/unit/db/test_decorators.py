"""异常包装与事务边界测试。

覆盖两个此前完全没有测试的框架级约定：
1. @handle_db_error 必须原样抛出领域异常，不能改写成 RuntimeError
   （改写会让注册在具体类型上的处理器与 403/400 状态码失效）。
2. @transactional 在业务中途失败时必须整体回滚，不留下脏数据。
"""
from datetime import datetime, timezone

import pytest
from sqlmodel import select

from app.db.database import init_db
from app.db.decorators import handle_db_error
from app.entity.persistent.file import FileEntity
from app.exception.errors import UserNotFoundException
from app.service.upload import scene_handler as scene_handler_module
from app.service.user_service import UserService

# 本模块直接使用 db_session（不经 TestClient），不会触发 app lifespan，需显式建表
init_db()


class _Boom(Exception):
    """测试用哨兵异常。"""


class _FakeService:
    """模拟 GenericService 的最小外壳：@handle_db_error 依赖 self.session。"""

    def __init__(self, session):
        self.session = session

    @handle_db_error()
    def raise_domain_error(self):
        raise UserNotFoundException()

    @handle_db_error()
    def raise_custom_error(self):
        raise _Boom("inner failure")

    @handle_db_error()
    def ok(self):
        return "fine"


class TestHandleDbErrorPreservesExceptionType:
    def test_domain_exception_type_is_not_rewritten(self, db_session):
        """回归：此前被包装成 RuntimeError，导致 403/404 变成 500。"""
        with pytest.raises(UserNotFoundException):
            _FakeService(db_session).raise_domain_error()

    def test_custom_exception_type_is_not_rewritten(self, db_session):
        with pytest.raises(_Boom):
            _FakeService(db_session).raise_custom_error()

    def test_exception_is_not_a_runtime_error(self, db_session):
        try:
            _FakeService(db_session).raise_domain_error()
        except Exception as exc:  # noqa: BLE001 - 断言的就是异常类型
            assert not isinstance(exc, RuntimeError), f"exception was rewritten as {type(exc).__name__}"
        else:
            pytest.fail("expected an exception")

    def test_success_path_still_returns_value(self, db_session):
        assert _FakeService(db_session).ok() == "fine"

    def test_service_layer_surfaces_domain_error(self, db_session):
        """真实 service：update_user_role 对不存在的用户抛 404 语义异常。"""
        with pytest.raises(UserNotFoundException):
            UserService(db_session).update_user_role(10 ** 9, "admin")


class _ExplodingSceneHandler:
    """授权放行，但落地阶段抛错，用于验证事务回滚。"""

    def __init__(self, real):
        self._real = real

    def authorize_upload(self, **kwargs):
        return self._real.authorize_upload(**kwargs)

    def finalize(self, **kwargs):
        raise _Boom("scene finalize failed")


class TestTransactionalRollback:
    """finalize 中途失败时，事务必须整体回滚，不留残留行。"""

    @staticmethod
    def _file_count(db_session):
        return len(db_session.exec(select(FileEntity)).all())

    def test_finalize_failure_rolls_back_all_writes(self, db_session, monkeypatch):
        """回归：FileEntity 插入后 handler.finalize 抛错时，插入必须被回滚。

        走 F 直接调用 finalize（走 OSS 回调需要伪造签名，与本题无关），
        只把真正的场景 handler 换成"落地即失败"的替身，因此授权/落库代码
        仍是生产实现。
        """
        from app.db.session import get_db
        from app.entity.persistent.upload_task import UploadTask
        from app.enum.storage_scene import UploadScene
        from app.enum.upload_task_status import UploadTaskStatus
        from app.service.file_upload_service import FileUploadService

        # 用独立 session 准备一条 PENDING 上传任务并提交
        prep = next(get_db())
        try:
            task = UploadTask(
                user_id=1,
                scene=UploadScene.DRIVE_FILE,
                file_hash="cafe" * 8,
                file_size=128,
                file_name="rollback.bin",
                file_info=None,
                context={"parent_folder_id": None},
                object_key="user/1/drive_file/rollback",
                status=UploadTaskStatus.PENDING,
                created_at=datetime.now(timezone.utc),
                expired_at=datetime.now(timezone.utc),
            )
            prep.add(task)
            prep.commit()
            task_id = task.id
        finally:
            prep.close()

        real = scene_handler_module.get_scene_handler(UploadScene.DRIVE_FILE)
        # get_scene_handler 被 import 进了 file_upload_service 的命名空间，必须patch该处
        monkeypatch.setattr(
            "app.service.file_upload_service.get_scene_handler",
            lambda scene: _ExplodingSceneHandler(real),
        )

        files_before = self._file_count(db_session)

        # 在 db_session 中加载任务实体，再交给 finalize（签名要求 UploadTask）
        task_row = db_session.get(UploadTask, task_id)
        assert task_row is not None

        with pytest.raises(_Boom):
            FileUploadService(db_session).finalize(task_row)

        db_session.expire_all()
        assert self._file_count(db_session) == files_before, (
            "transaction was not rolled back: file rows remain after finalize failure"
        )

