from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from alembic import command
from app.db.repository import BaseRepository


class SampleBase(DeclarativeBase):
    """Separate metadata, so the sample table never reaches a real migration."""


class Sample(SampleBase):
    __tablename__ = "sample"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class SampleRepository(BaseRepository[Sample]):
    model = Sample


def test_migrations_are_reversible_and_match_the_models(alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)


def test_session_uses_the_test_database(db_session: Session) -> None:
    assert db_session.scalar(text("SELECT current_database()")).endswith("_test")


def test_repository_add_get_delete(db_session: Session) -> None:
    SampleBase.metadata.create_all(db_session.connection())
    repository = SampleRepository(db_session)

    sample = repository.add(Sample(name="first"))
    assert repository.get(sample.id) is sample

    repository.delete(sample)
    assert repository.get(sample.id) is None
