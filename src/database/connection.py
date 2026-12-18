from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from src.database.config import settings

# 1. El Motor (Engine)
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    # echo=True  # Descomenta esto solo en desarrollo si quieres ver el SQL real en la terminal
)

# 2. La Fábrica de Sesiones (SessionLocal)
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# 3. La Clase Base para los Modelos
Base = declarative_base()


# 4. Dependencia para FastAPI
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()