from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# Import our settings and database Base/Models to track table metadata
from app.core.config import settings
from app.database import Base
from app.models.user import User
from app.models.group import Group
from app.models.group_member import GroupMember
from app.models.message import Message

# This is the Alembic Config object, which provides access to values within the .ini file
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set the metadata of all registered models to track for migrations
target_metadata = Base.metadata

def get_sync_db_url(url: str) -> str:
    """
    Translates asynchronous database connection strings (e.g. starting with sqlite+aiosqlite 
    or postgresql+asyncpg) back to synchronous equivalents (sqlite or postgresql)
    to allow Alembic to execute migrations successfully.
    """
    if url.startswith("sqlite+aiosqlite://"):
        return url.replace("sqlite+aiosqlite://", "sqlite://", 1)
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql://", 1)
    return url

sync_db_url = get_sync_db_url(settings.DATABASE_URL)

def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    Configures the context with just a URL without creating a connection engine.
    """
    context.configure(
        url=sync_db_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.
    Creates a database connection engine and associates it with the migration context.
    """
    # Dynamically inject the synchronous database URL into configuration settings
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = sync_db_url

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, 
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
