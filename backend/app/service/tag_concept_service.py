from sqlmodel import Session

from app.service.common_service import GenericService
from app.entity.persistent.tag import TagConcept


class TagConceptService(GenericService[TagConcept]):

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=TagConcept)

