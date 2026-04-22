from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Base = declarative_base()
class Base(DeclarativeBase):
    pass

from .config import get_settings

settings = get_settings()
print(settings.DATABASE_URL)
print(settings.GOOGLE_GEMINI_API_KEY)
async_database_url = settings.DATABASE_URL
engine = create_async_engine(async_database_url)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    async with async_session() as session:
        yield session