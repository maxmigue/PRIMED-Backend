# File: app\services\CausalesService.py
# Created: 2025-07-08

from sqlalchemy import select, asc
from sqlalchemy.orm import Session
from app.models import CausalesEliminacion
from app.schemas.causal import CausalCreate
from app.const.const import CAUSALES_RETORNO_NUMEROS


class CausalesService:
    def __init__(self, db: Session):
        self.db = db

    # Listar todo desde BD
    def listar_causales(self):
        return self.db.query(CausalesEliminacion).all()

    # Labels activos y ordenados por numero desde BD
    def obtener_label_causal(self):
        """
        Retorna causales ACTIVAS desde BD (tabla Causales_Eliminacion).
        """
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

    # Helper: obtener causal por ID desde BD
    def obtener_causal_por_id(self, causal_id: int):
        """
        Obtiene el objeto causal completo desde BD por su ID.
        """
        causal = (
            self.db.query(CausalesEliminacion)
            .filter(CausalesEliminacion.id == causal_id)
            .first()
        )
        return causal
    
    # Helper: obtener número de causal dado su ID
    def obtener_numero_causal_por_id(self, causal_id: int) -> int:
        """
        Mapea causal_id a número de causal desde BD.
        Retorna el numero o lanza excepción si no existe.
        """
        causal = self.obtener_causal_por_id(causal_id)
        if not causal:
            raise ValueError(f"Causal ID {causal_id} no existe en BD")
        return causal.numero
    
    # Helper: obtener nombre de causal por ID
    def obtener_nombre_causal_por_id(self, causal_id: int) -> str:
        """
        Retorna el nombre de la causal desde BD.
        """
        causal = self.obtener_causal_por_id(causal_id)
        if not causal:
            raise ValueError(f"Causal ID {causal_id} no existe en BD")
        return causal.nombre
    
    # Helper: verificar si causal permite retorno a lista de espera
    def es_causal_retorno(self, numero: int) -> bool:
        """
        Retorna True si la causal (por número) permite retorno a lista de espera.
        Usa const CAUSALES_RETORNO_NUMEROS.
        """
        return numero in CAUSALES_RETORNO_NUMEROS

    # Crear desde BD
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

    # Eliminar por id desde BD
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

    # Actualizar por id desde BD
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
