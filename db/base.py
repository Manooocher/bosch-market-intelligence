"""SQLAlchemy base configuration for PostgreSQL async engine."""

import os
from dotenv import load_dotenv
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

load_dotenv()  # ensure .env is applied regardless of how the app is launched


def require_db_password() -> str:
    """Return DB_PASSWORD. It has no default: this repository is public."""
    password = os.getenv("DB_PASSWORD")
    if not password:
        raise RuntimeError("DB_PASSWORD is not set. Set it in the environment or in .env (see .env.example).")
    return password


def database_url(drivername: str) -> URL:
    """Database address from DB_*. URL.create escapes special characters in the password."""
    return URL.create(
        drivername,
        username=os.getenv("DB_USER", "torob"),
        password=require_db_password(),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "torob_intel"),
    )


DB_URL = os.getenv("DB_URL") or database_url("postgresql+asyncpg")

engine = create_async_engine(DB_URL, echo=False, pool_size=10, max_overflow=20)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_session():
    async with async_session() as session:
        yield session


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
