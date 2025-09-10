# File: app/services/MedicalService.py
# Created: 2025-06-17

from datetime import date, datetime
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session
from app.models import InformacionMedica, PeriodoEspera
from app.schemas.medical import InformacionMedicaCreate


class MedicalService:
    def __init__(self, db: Session):
        self.db = db
        
        
    def get_medical_by_pacient_id(self, paciente_id: int):
        return (
            self.db.query(InformacionMedica)
            .join(InformacionMedica.periodo_espera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(InformacionMedica.fecha_creacion.desc())
            .first()
        )

    def _to_date(self, value) -> Optional[date]:
        if value is None:
            return None
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        if isinstance(value, datetime):
            return value.date()
        # Si llega en string ISO (opcional), intenta parse simple
        try:
            return datetime.fromisoformat(str(value)).date()
        except Exception:
            return None  # mantenemos la lógica suave: no truena

    def create_medical(self, payload: InformacionMedicaCreate, paciente_id: int):
        # Normaliza a dict sin None
        data = payload.model_dump(exclude_none=True)

        # Normaliza plazo_maximo_cirugia a date (misma intención de tu código)
        if "plazo_maximo_cirugia" in data:
            data["plazo_maximo_cirugia"] = self._to_date(
                data.get("plazo_maximo_cirugia")
            )

        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera))
            .first()
        )
        if not periodo:
            return None  # sin periodo activo

        obj = InformacionMedica(**data, periodo_espera_id=periodo.id)
        # Mantiene tu lógica: fecha_creacion = inicio del período
        obj.fecha_creacion = periodo.fecha_inicio_espera

        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update_medical(self, payload: InformacionMedicaCreate, id: int):
        medical: Optional[InformacionMedica] = (
            self.db.query(InformacionMedica).filter(InformacionMedica.id == id).first()
        )
        if not medical:
            return None

        data = payload.model_dump(exclude_none=True)
        # Normaliza plazo_maximo_cirugia a date si viene
        if "plazo_maximo_cirugia" in data:
            data["plazo_maximo_cirugia"] = self._to_date(
                data.get("plazo_maximo_cirugia")
            )

        # Aplica solo campos que existan en el modelo
        for key, value in data.items():
            if hasattr(medical, key):
                setattr(medical, key, value)

        self.db.commit()
        self.db.refresh(medical)
        return medical
