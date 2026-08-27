from sqlmodel import Session, select
from typing import TypeVar, Generic, Any
from app.db.decorators import handle_db_error


class BaseService:
    pass


class SessionService(BaseService):
    session: Session

    def __init__(self, session: Session):
        self.session = session


EntityType = TypeVar("EntityType")
CreateSchemaType = TypeVar("CreateSchemaType")


class GenericService(SessionService, Generic[EntityType]):
    def __init__(
            self,
            *,
            session: Session,
            entity_class: type[EntityType],
            # create_schema_class: type[CreateSchemaType] = None
    ):
        super().__init__(session=session)
        self.entity_class = entity_class
        # self.create_schema_class = create_schema_class  # 可选

    @handle_db_error()
    def create(self, obj_in: EntityType | Any) -> EntityType | None:
        """
        创建单条数据
        :param obj_in: 创建数据的 Pydantic 模型或 ORM 模型
        :return: 创建后的 ORM 对象
        """

        if isinstance(obj_in, self.entity_class):
            # 如果已经是 ORM 实例，直接使用
            db_obj = obj_in
        else:
            # 如果是 Pydantic，转字典创建;将DTO包装成ORM，但由于部分特殊字段不同，需调用特殊构造方法(更多参数,上方if分支)
            db_obj = self.entity_class(obj_in)

        self.session.add(db_obj)
        self.session.flush()

        return db_obj

    @handle_db_error()
    def delete_by_id(self, entity_id: int) -> bool:
        entity = self.get_by_id(entity_id)
        if entity is None:
            return False
        self.session.delete(entity)
        return True

    def get_by_id(self, entity_id: int) -> EntityType | None:
        return self.session.get(self.entity_class, entity_id)

    @handle_db_error()
    def update_by_id(self, entity_id: int, entity_in: EntityType) -> EntityType | None:
        # entity_type = self.entity_class
        entity = self.get_by_id(entity_id)
        if entity is None:
            return None

        # 使用 dict 方式安全更新，只覆盖有值的字段
        update_data = entity_in.model_dump() if hasattr(entity_in, 'model_dump') else dict(entity_in)

        for key, value in update_data.items():
            # 跳过不可更新字段（如id、create_time）
            if key not in ['id', 'create_time'] and value is not None:
                setattr(entity, key, value)

        return entity

    @handle_db_error()
    def soft_delete(self, entity_id: int) -> bool:
        entity = self.get_by_id(entity_id)
        if not entity:
            return False

        # 只在字段存在时才处理
        if hasattr(entity, "is_deleted"):
            setattr(entity, "is_deleted", True)

        return True


class SoftDeleteService(GenericService[EntityType], Generic[EntityType]):
    def __init__(
            self,
            *,
            session: Session,
            entity_class: type[EntityType],
    ):
        super().__init__(
            session=session,
            entity_class=entity_class
        )

    def get_by_id(
            self,
            entity_id: int,
            include_deleted: bool = False
    ) -> EntityType | None:
        """
        根据ID查询

        :param entity_id: 主键
        :param include_deleted: 是否包含已删除数据
        """

        entity = self.session.get(
            self.entity_class,
            entity_id
        )

        if entity is None:
            return None

        if (
                not include_deleted
                and hasattr(entity, "is_deleted")
                and entity.is_deleted
        ):
            return None

        return entity

    @handle_db_error()
    def soft_delete(
            self,
            entity_id: int
    ) -> bool:
        """
        软删除

        仅修改 is_deleted 字段
        """

        entity = self.get_by_id(
            entity_id,
            include_deleted=True
        )

        if entity is None:
            return False

        if not hasattr(entity, "is_deleted"):
            raise AttributeError(
                f"{self.entity_class.__name__} does not support soft delete"
            )

        entity.is_deleted = True

        self.session.add(entity)

        return True

    @handle_db_error()
    def restore(
            self,
            entity_id: int
    ) -> bool:
        """
        恢复删除
        """

        entity = self.get_by_id(
            entity_id,
            include_deleted=True
        )

        if entity is None:
            return False

        if not hasattr(entity, "is_deleted"):
            raise AttributeError(
                f"{self.entity_class.__name__} does not support soft delete"
            )

        entity.is_deleted = False

        self.session.add(entity)

        return True

    def list_all(
            self,
            include_deleted: bool = False
    ):
        """
        查询列表
        """

        statement = select(self.entity_class)

        result = self.session.exec(statement)

        entities = result.all()

        if include_deleted:
            return entities

        return [
            item
            for item in entities
            if not getattr(item, "is_deleted", False)
        ]
