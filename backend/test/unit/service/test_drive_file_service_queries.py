"""DriveFileService 列表查询的 N+1 回归测试。

原实现对每个 drive_file 单独查一次 FileEntity，且在推导式的取值与 if 条件里
各查一次（等于每行两次查询）。这里用查询计数器锁住"查询数与文件数无关"。
"""
from datetime import datetime, timezone

from sqlalchemy import text
from sqlmodel import Session, select

from app.db.database import init_db
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.drive_file_share import DriveFileShare
from app.entity.persistent.file import FileEntity
from app.enum.drive_file_share_role import DriveFileShareRole
from app.enum.storage_type import StorageType
from app.service.drive_file_service import DriveFileService
from app.service.drive_file_share_service import DriveFileShareService

# 本模块直接用 db_session，不经 TestClient，需显式建表
init_db()


def _seed_files(db_session, count: int, *, folder_id: int | None, user_id: int) -> list[int]:
    """建 count 个 (DriveFile, FileEntity) 对并授予 user_id 归属，返回 drive_file ids。"""
    now = datetime.now(timezone.utc)
    drive_file_ids = []
    for index in range(count):
        file_entity = FileEntity(
            original_name=f"f{index}.bin",
            storage_type=StorageType.OSS,
            size=10 + index,
            uri=f"bucket/f{index}.bin",
            hash=f"{user_id}{index:06d}",
            created_at=now,
        )
        db_session.add(file_entity)
        db_session.flush()

        drive_file = DriveFile(file_id=file_entity.id, folder_id=folder_id, created_at=now)
        db_session.add(drive_file)
        db_session.flush()
        drive_file_ids.append(drive_file.id)

        db_session.add(DriveFileShare(
            drive_file_id=drive_file.id, user_id=user_id, role=DriveFileShareRole.OWNER
        ))
    db_session.commit()
    return drive_file_ids


def _isolate_shares(monkeypatch, drive_file_ids):
    """把 get_user_file_shares 限制到本用例造的 share，避免共享 test.db 互相干扰。"""
    wanted = set(drive_file_ids)
    monkeypatch.setattr(
        DriveFileShareService,
        "get_user_file_shares",
        lambda self, uid: [
            share for share in self.session.exec(
                select(DriveFileShare).where(DriveFileShare.user_id == uid)
            ).all()
            if share.drive_file_id in wanted
        ],
    )


class _QueryCounter:
    """统计 ORM 实际发出的查询次数。"""

    def __init__(self, session: Session):
        self.session = session
        self.count = 0
        self._original = session.exec

    def __enter__(self):
        def counting_exec(*args, **kwargs):
            self.count += 1
            return self._original(*args, **kwargs)

        self.session.exec = counting_exec
        return self

    def __exit__(self, *exc_info):
        del self.session.exec
        return False


class TestFolderListingQueries:
    def test_uses_a_single_query(self, db_session):
        user_id, folder_id = 7_000_001, 8_000_001
        _seed_files(db_session, 5, folder_id=folder_id, user_id=user_id)

        with _QueryCounter(db_session) as counter:
            resources = DriveFileService(db_session).get_drive_file_with_file_by_folder_id(folder_id)

        assert len(resources) == 5
        assert counter.count == 1, f"folder listing should issue exactly 1 join query, got {counter.count}"

    def test_still_hides_soft_deleted(self, db_session):
        """优化不能破坏软删除过滤。"""
        user_id, folder_id = 7_000_005, 8_000_005
        drive_file_ids = _seed_files(db_session, 3, folder_id=folder_id, user_id=user_id)
        removed = drive_file_ids[0]
        db_session.exec(
            text("UPDATE drive_file SET is_deleted = 1 WHERE id = :i"), params={"i": removed}
        )
        db_session.commit()

        resources = DriveFileService(db_session).get_drive_file_with_file_by_folder_id(folder_id)
        assert len(resources) == 2
        assert all(resource.drive.id != removed for resource in resources)


class TestRootListingQueries:
    def test_query_count_is_constant(self, db_session, monkeypatch):
        user_id = 7_000_002
        drive_file_ids = _seed_files(db_session, 50, folder_id=None, user_id=user_id)
        _isolate_shares(monkeypatch, drive_file_ids)

        with _QueryCounter(db_session) as counter:
            resources = DriveFileService(db_session).get_user_root_drive_file_with_file(user_id)

        assert len(resources) == 50
        # 固定 3 次：share 列表 + DriveFile 聚合 + FileEntity 聚合（与文件数无关）
        assert counter.count == 3, f"root listing has N+1: {counter.count} queries (50 files)"

    def test_does_not_grow_with_file_count(self, db_session, monkeypatch):
        """核心断言：文件数放大 20 倍，查询数不变。"""
        counts = []
        for total, user_id in ((2, 7_000_003), (40, 7_000_004)):
            drive_file_ids = _seed_files(db_session, total, folder_id=None, user_id=user_id)
            _isolate_shares(monkeypatch, drive_file_ids)
            with _QueryCounter(db_session) as counter:
                DriveFileService(db_session).get_user_root_drive_file_with_file(user_id)
            counts.append(counter.count)

        assert counts[0] == counts[1], f"query count grows with file count: {counts}"

    def test_drive_file_without_file_entity_is_skipped(self, db_session, monkeypatch):
        """孤儿 DriveFile（无对应 FileEntity）不应导致异常，也不应出现在结果里。"""
        user_id = 7_000_006
        drive_file_ids = _seed_files(db_session, 2, folder_id=None, user_id=user_id)

        orphan = DriveFile(file_id=10 ** 9, folder_id=None, created_at=datetime.now(timezone.utc))
        db_session.add(orphan)
        db_session.flush()
        db_session.add(DriveFileShare(
            drive_file_id=orphan.id, user_id=user_id, role=DriveFileShareRole.OWNER
        ))
        db_session.commit()
        _isolate_shares(monkeypatch, [*drive_file_ids, orphan.id])

        resources = DriveFileService(db_session).get_user_root_drive_file_with_file(user_id)
        assert len(resources) == 2
