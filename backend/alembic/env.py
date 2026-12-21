from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.config import settings
from app.db import Base

# Registers every model on Base.metadata so autogenerate can see their tables
# (app/models/__init__.py imports them all).
import app.models  # noqa: E402, F401

config = context.config

# Callers like the test suite set configure_logger=False, so running
# migrations doesn't replace their logging setup with alembic.ini's.
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

# Metadata that `alembic revision --autogenerate` compares against the database
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generate SQL without connecting to the database (`alembic upgrade head --sql`)."""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to the database and apply migrations."""
    connectable = create_engine(settings.database_url, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
