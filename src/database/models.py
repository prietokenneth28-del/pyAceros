from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, func
from src.database.connection import Base


class Documento(Base):
    __tablename__ = "documentos"

    id          = Column(Integer, primary_key=True, index=True)
    muestra     = Column(String(255), unique=True, nullable=False)
    tipo_Acero  = Column(String(128), unique=True, index=True, nullable=False)
    tratamiento = Column(bool, nullable=False)
    