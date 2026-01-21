# File: app/services/PsicosocialService.py
# Created: 2025-06-17

from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models import InformacionPsicosocial, PeriodoEspera
from app.schemas.psicosocial import InformacionPsicosocialCreate

class PsicosocialService:
    def __init__(self, db: Session):
        self.db = db

    def get_psicosocial_by_pacient_id(self, paciente_id: int):
        # Buscar la información psicosocial más reciente de cualquier periodo activo
        result = (
            self.db.query(InformacionPsicosocial)
            .join(InformacionPsicosocial.periodo_espera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(InformacionPsicosocial.fecha_creacion))
            .first()
        )
        
        # Si no hay información en periodos activos, buscar en todos los periodos
        if not result:
            result = (
                self.db.query(InformacionPsicosocial)
                .join(InformacionPsicosocial.periodo_espera)
                .filter(PeriodoEspera.paciente_id == paciente_id)
                .order_by(desc(InformacionPsicosocial.fecha_creacion))
                .first()
            )
        
        return result

    def create_psicosocial(
        self,
        psicosocial: InformacionPsicosocialCreate,
        paciente_id: int,
    ):
        periodo: Optional[PeriodoEspera] = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .first()
        )
        if not periodo:
            # Mantengo la semántica “no truena”; devuelve None si no hay período activo.
            return None

        data = psicosocial.model_dump(exclude_none=True)
        obj = InformacionPsicosocial(**data, periodo_espera_id=periodo.id)

        # Conserva tu lógica: la fecha de creación se inicializa con la de inicio de espera
        obj.fecha_creacion = periodo.fecha_inicio_espera

        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update_psicosocial(
        self,
        psicosocial: InformacionPsicosocialCreate,
        id: int,
    ):
        obj: Optional[InformacionPsicosocial] = (
            self.db.query(InformacionPsicosocial)
            .filter(InformacionPsicosocial.id == id)
            .first()
        )
        if not obj:
            return None

        # Actualiza solo campos presentes (no pisa con None)
        data = psicosocial.model_dump(exclude_none=True)
        for k, v in data.items():
            setattr(obj, k, v)

        self.db.commit()
        self.db.refresh(obj)
        return obj
