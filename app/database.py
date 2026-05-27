from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from app.core.config import settings

def get_async_db_url(url: str) -> str:
    """
    Translates synchronous database URLs (like sqlite:// or postgresql://) 
    to their async equivalents (sqlite+aiosqlite:// or postgresql+asyncpg://)
    to facilitate transparent async database operations.
    """
    if url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)
    if url.startswith("postgresql://") and not url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://") and not url.startswith("postgresql+asyncpg://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url

async_db_url = get_async_db_url(settings.DATABASE_URL)

# Connection arguments (e.g. check_same_thread for SQLite)
connect_args = {}
if "sqlite" in async_db_url:
    connect_args["check_same_thread"] = False

# Create the async engine
engine = create_async_engine(
    async_db_url,
    connect_args=connect_args,
    echo=False
)

# Async session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False
)

Base = declarative_base()
