from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models. Domain models register here
    starting with the sprint that introduces them (none yet)."""
