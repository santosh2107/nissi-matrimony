from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import get_settings
from app.db.base import Base
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.billing import models as billing_models  # noqa: F401
from app.modules.chat import models as chat_models  # noqa: F401
from app.modules.connections import models as connections_models  # noqa: F401
from app.modules.content import models as content_models  # noqa: F401
from app.modules.discovery import models as discovery_models  # noqa: F401
from app.modules.matchmaking import models as matchmaking_models  # noqa: F401
from app.modules.moderation import models as moderation_models  # noqa: F401
from app.modules.notifications import models as notifications_models  # noqa: F401
from app.modules.platform import models as platform_models  # noqa: F401
from app.modules.profiles import models as profiles_models  # noqa: F401
from app.modules.users import models as users_models  # noqa: F401
from app.modules.verification import models as verification_models  # noqa: F401

# Import every module's models here, so Base.metadata has them for autogenerate.

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
