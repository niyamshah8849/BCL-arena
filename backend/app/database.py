from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import settings


def _normalize_database_url(url: str) -> str:
    # Render/Neon sometimes provide postgres:// which SQLAlchemy may not resolve to psycopg.
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://") and "+" not in url.split("://", 1)[0]:
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


database_url = _normalize_database_url(settings.database_url)
is_sqlite = database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {"connect_timeout": 10}
engine_kwargs = {"pool_pre_ping": True, "connect_args": connect_args}
if not is_sqlite:
    # Supabase's session pooler limits each project to 15 clients total.
    # Keep this process well under that limit and recycle idle connections.
    engine_kwargs.update(pool_size=5, max_overflow=0, pool_timeout=30, pool_recycle=1800)
engine = create_engine(database_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
