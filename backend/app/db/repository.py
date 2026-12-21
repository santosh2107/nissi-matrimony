from typing import Any

from sqlalchemy.orm import DeclarativeBase, Session


class BaseRepository[ModelT: DeclarativeBase]:
    """Data access for one model; domain repositories subclass it and set `model`.

    Repositories flush but never commit. The service owns the transaction, so
    one use case can span several repositories atomically.
    """

    model: type[ModelT]

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, entity_id: Any) -> ModelT | None:
        return self.db.get(self.model, entity_id)

    def add(self, entity: ModelT) -> ModelT:
        self.db.add(entity)
        self.db.flush()
        return entity

    def delete(self, entity: ModelT) -> None:
        self.db.delete(entity)
        self.db.flush()
