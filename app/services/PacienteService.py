# File: app/services/PacienteService.py
# Created: 2025-05-29

from datetime import datetime, timezone, date
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.sql import expression
from app.models import (
    Paciente,
    PeriodoEspera,
    DetallePacientePatologia,
    MedicoPeriodoEspera,
)
from app.schemas.paciente import PacientCreate


def _normalize_rut(rut: str) -> str:
    # Mantiene tu intención original de quitar ceros a la izquierda
    return (rut or "").lstrip("0").strip()


def _normalize_phone(phone: str) -> str:
    p = (phone or "").strip()
    return p if p.startswith("+") else f"+{p}" if p else p


class PacientService:
    def __init__(self, db: Session):
        self.db = db

    # --- CREATE ---
    def agregar_paciente(self, paciente: PacientCreate):
        rut_limpio = _normalize_rut(paciente.rut)

        # ¿Existe ya?
        existing = self.db.query(Paciente).filter_by(rut=rut_limpio).first()
        if existing:
            return existing

        new_pacient = Paciente(
            edad=paciente.edad,
            ficha_clinica=str(paciente.fichaClinica),
            nombre=paciente.nombre,
            rut=rut_limpio,
            telefono=_normalize_phone(paciente.telefono),
            genero=paciente.genero,
        )
        self.db.add(new_pacient)
        self.db.flush()  # genera new_pacient.id

        # Periodo en espera (activo)
        fecha_inicio = paciente.fecha_inicio_espera or datetime.now(timezone.utc).date()
        new_periodo = PeriodoEspera(
            paciente_id=new_pacient.id,
            fecha_inicio_espera=fecha_inicio,
            active=True,
        )
        self.db.add(new_periodo)
        self.db.flush()  # genera new_periodo.id

        # Medico tratante (si viene), asignar por relación para no depender del id antes del flush
        if getattr(paciente, "medico_tratante", None):
            mpe = MedicoPeriodoEspera(
                medico_id=paciente.medico_tratante,
                periodo_espera=new_periodo,  # << relación, no FK manual
            )
            self.db.add(mpe)

        # Patologías del periodo
        for patologia_id in getattr(paciente, "patologias", []) or []:
            self.db.add(
                DetallePacientePatologia(
                    periodo_espera=new_periodo,
                    patologia_id=patologia_id,
                    detalle="Diagnóstico confirmado",
                )
            )

        self.db.commit()
        self.db.refresh(new_pacient)
        return new_pacient

    # --- READ ---
    def listar_pacientes(self):
        return self.db.query(Paciente).all()

    def get_general_info_by_id(self, paciente_id: int):
        info = (
            self.db.query(
                Paciente.id,
                Paciente.rut,
                Paciente.nombre,
                Paciente.edad,
                Paciente.ficha_clinica,
                Paciente.genero,
                Paciente.telefono,
            )
            .filter(Paciente.id == paciente_id)
            .first()
        )
        if not info:
            # Mantener la lógica de “consultar y responder”; aquí devolvemos None coherente
            return None

        periodo: Optional[PeriodoEspera] = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .first()
        )
        posicion_lista = getattr(periodo, "posicion_lista", None)

        detalles_patologias = (
            self.db.query(DetallePacientePatologia)
            .join(DetallePacientePatologia.periodo_espera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .all()
        )
        patologias = [d.patologia_id for d in detalles_patologias]

        keys = [
            "id",
            "rut",
            "nombre",
            "edad",
            "ficha_clinica",
            "genero",
            "telefono",
            "posicion_lista",
        ]
        result = dict(zip(keys, list(info) + [posicion_lista]))
        result["patologias"] = patologias
        return result

    def get_top_pacients(self):
        return (
            self.db.query(Paciente)
            .options(
                joinedload(Paciente.periodo_espera)
                .joinedload(PeriodoEspera.detalle_patologia)
                .joinedload(DetallePacientePatologia.patologia)
            )
            .join(Paciente.periodo_espera)
            .filter(
                PeriodoEspera.active.is_(True),
                PeriodoEspera.ingreso_score.is_not(None),
            )
            .order_by(PeriodoEspera.posicion_lista.asc())
            .limit(20)
            .all()
        )

    # --- UPDATE ---
    def actualizar_paciente(self, paciente_id: int, paciente: PacientCreate):
        existing = self.db.query(Paciente).filter(Paciente.id == paciente_id).first()
        if not existing:
            return None  # Mantengo la lógica de retorno “silencioso”; si prefieres 404, hazlo en el router.

        # Datos básicos (normalizados de forma consistente)
        existing.edad = paciente.edad
        existing.ficha_clinica = str(paciente.fichaClinica)
        existing.nombre = paciente.nombre
        existing.rut = _normalize_rut(paciente.rut)
        existing.telefono = _normalize_phone(paciente.telefono)
        existing.genero = paciente.genero

        # Periodo activo
        periodo_activo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .first()
        )
        if not periodo_activo:
            # Si no hay periodo activo, confirmo la misma semántica: no truena, actualiza datos básicos.
            self.db.commit()
            self.db.refresh(existing)
            return existing

        # Reset de patologías del periodo activo
        (
            self.db.query(DetallePacientePatologia)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo_activo.id)
            .delete(synchronize_session=False)
        )

        # Nuevas patologías
        for patologia_id in getattr(paciente, "patologias", []) or []:
            self.db.add(
                DetallePacientePatologia(
                    periodo_espera_id=periodo_activo.id,
                    patologia_id=patologia_id,
                    detalle="Diagnóstico confirmado",
                )
            )

        self.db.commit()
        self.db.refresh(existing)
        return existing

    # --- ADMISIÓN ---
    def admision_date(self, paciente_id: int):
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera))
            .first()
        )
        return getattr(periodo, "fecha_inicio_espera", None)

    def update_admision_date(self, paciente_id: int, admision_date: date):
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
            return None

        periodo.fecha_inicio_espera = admision_date
        self.db.commit()
        self.db.refresh(periodo)
        return periodo
