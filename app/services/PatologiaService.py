# File: app/services/PatologiaService.py
# Created: 2025-07-28

from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Patologia
from app.schemas.patologia import PatologyCreate


def _normalize_name(name: str) -> str:
    # quita espacios extra y mantiene tu lógica de case-insensitive para existencia
    base = (name or "").strip()
    base = " ".join(base.split())
    return base


class PatologiaService:
    def __init__(self, db: Session):
        self.db = db

    def listar_patologias(self):
        # No mutamos entidades ORM para “titlecase”; armamos el payload de salida
        rows: list[Patologia] = (
            self.db.query(Patologia).order_by(Patologia.nombre.asc()).all()
        )
        # Suponiendo que PatologyRead tiene al menos id y nombre;
        # agrega otros campos si existen en tu schema.
        return [
            {
                "id": p.id,
                "nombre": (p.nombre or "").title(),
            }
            for p in rows
        ]

    def agregar_patologia(self, patologia: PatologyCreate):
        nombre_norm = _normalize_name(patologia.nombre).lower()

        # Búsqueda case-insensitive (sin literal() innecesario)
        existente = (
            self.db.query(Patologia)
            .filter(func.lower(Patologia.nombre) == nombre_norm)
            .first()
        )
        if existente:
            return existente

        # Mantengo tu lógica: guardas lo que llega (solo normalizo espacios)
        nueva = Patologia(
            **patologia.model_dump(exclude_none=True),
        )
        nueva.nombre = _normalize_name(nueva.nombre)

        self.db.add(nueva)
        self.db.commit()
        self.db.refresh(nueva)
        return nueva
