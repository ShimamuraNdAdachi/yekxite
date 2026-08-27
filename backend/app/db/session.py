from collections.abc import Generator
from sqlmodel import Session

from app.db.database import get_db_engine


def get_db() -> Generator[Session, None, None]:
    engine = get_db_engine()
    with Session(engine) as session:
        yield session
