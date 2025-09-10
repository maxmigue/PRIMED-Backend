# File: app\services\CausalesService.py
# Created: 2025-07-08


from sqlalchemy import select, asc
from sqlalchemy.orm import Session
from app.models import CausalesEliminacion
from app.schemas.causal import CausalCreate


class CausalesService:
    def __init__(self, db: Session):
        self.db = db

    # Listar todo
    def listar_causales(self):
        return self.db.query(CausalesEliminacion).all()

    # Labels activos y ordenados por numero
    def obtener_label_causal(self):
        stmt = (
            select(
                CausalesEliminacion.id,
                CausalesEliminacion.numero,
                CausalesEliminacion.nombre,
            )
            .where(CausalesEliminacion.activo.is_(True))
            .order_by(asc(CausalesEliminacion.numero))
        )
        return self.db.execute(stmt).mappings().all()

    # Crear
    def agregar_causal(self, causal: CausalCreate):
        try:
            nuevo = CausalesEliminacion(**causal.dict())
            self.db.add(nuevo)
            self.db.commit()
            self.db.refresh(nuevo)
            return nuevo
        except Exception:
            self.db.rollback()
            raise

    # Eliminar por id (retorna objeto eliminado o None)
    def eliminar_causal(self, id: int):
        try:
            obj = (
                self.db.query(CausalesEliminacion)
                .filter(CausalesEliminacion.id == id)
                .first()
            )
            if not obj:
                return None
            self.db.delete(obj)
            self.db.commit()
            return obj
        except Exception:
            self.db.rollback()
            raise

    # Actualizar por id (retorna actualizado o None si no existe)
    def actualizar_causal(self, id: int, causal: CausalCreate):
        try:
            obj = (
                self.db.query(CausalesEliminacion)
                .filter(CausalesEliminacion.id == id)
                .first()
            )
            if not obj:
                return None
            obj.numero = causal.numero
            obj.nombre = causal.nombre
            # Si tu schema tiene 'activo' y quieres permitir actualizarlo:
            if "activo" in causal.dict():
                obj.activo = causal.dict()["activo"]
            self.db.commit()
            self.db.refresh(obj)
            return obj
        except Exception:
            self.db.rollback()
            raise
