# File: app\services\DatabaseSevice.py
# Created: 2025-06-10

from sqlalchemy import desc, asc
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional
from app.models import (
    Paciente,
    PeriodoEspera,
    DetallePacientePatologia,
    Diagnostico,
    DetalleDiagnostico,
    InformacionMedica,
    InformacionPsicosocial,
)


def get_all_pacients(db: Session):
    return (
        db.query(Paciente)
        .join(Paciente.periodo_espera)
        .filter(PeriodoEspera.fecha_fin_espera == None)
        .all()
    )


def pendingPacients(db: Session):
    return (
        db.query(Paciente)
        .join(Paciente.periodo_espera)
        .filter(PeriodoEspera.fecha_fin_espera == None)
        .all()
    )


def waiting_periods_active(db: Session) -> list[PeriodoEspera]:
    return (
        db.query(PeriodoEspera)
        .filter(PeriodoEspera.active == True)
        .join(
            PeriodoEspera.informacion_medica
        )  # Inner join asegura que exista información médica
        .join(
            PeriodoEspera.informacion_psicosocial
        )  # Inner join asegura que exista información psicosocial
        .all()
    )




# -- Periodos de Espera Activos -- #
def periods_active(db: Session) -> list[PeriodoEspera]:
    return (
        db.query(PeriodoEspera)
        .filter(PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None)
        .all()
    )


# -- Rangos de Edad -- #
def ageRange(db: Session):
    e_min = (
        db.query(Paciente)
        .join(Paciente.periodo_espera)
        .filter(PeriodoEspera.active == True)
        .order_by(asc(Paciente.edad))
        .first()
        .edad
    )
    e_max = (
        db.query(Paciente)
        .join(Paciente.periodo_espera)
        .filter(PeriodoEspera.active == True)
        .order_by(desc(Paciente.edad))
        .first()
        .edad
    )
    return e_min, e_max


# -- Diagnoticos -- #
def n_diagnostic(db: Session, periodo_id: int) -> list[Diagnostico]:
    return (
        db.query(Diagnostico)
        .join(Diagnostico.detalle_diagnostico)
        .join(DetalleDiagnostico.periodo_espera)
        .filter(
            PeriodoEspera.id == periodo_id,
            PeriodoEspera.active.is_(True),
        )
        .all()
    )


# -- Comorbilidades -- #
def n_comorbility(db: Session, periodo_id: int) -> int:
    return (
        db.query(DetallePacientePatologia)
        .filter(DetallePacientePatologia.periodo_espera_id == periodo_id)
        .count()
    )


# -- Informacion Medica -- #
def recent_medical(db: Session, periodo_id: int) -> Optional[InformacionMedica]:
    return (
        db.query(InformacionMedica)
        .filter(InformacionMedica.periodo_espera_id == periodo_id)
        .order_by(desc(InformacionMedica.fecha_creacion))
        .first()
    )


def medical_in_range(
    db: Session, periodo_espera_id: int, start: datetime, end: datetime
) -> list[InformacionMedica]:
    return (
        db.query(InformacionMedica)
        .filter(
            InformacionMedica.periodo_espera_id == periodo_espera_id,
            InformacionMedica.fecha_creacion.between(start, end),
        )
        .order_by(desc(InformacionMedica.fecha_creacion))
        .first()
    )


# -- Informacion Psicosocial -- #
def recent_psicosocial(
    db: Session, periodo_id: int
) -> Optional[InformacionPsicosocial]:
    return (
        db.query(InformacionPsicosocial)
        .filter(InformacionPsicosocial.periodo_espera_id == periodo_id)
        .order_by(desc(InformacionPsicosocial.fecha_creacion))
        .first()
    )


def psicosocial_in_range(
    db: Session, periodo_espera_id: int, start: datetime, end: datetime
) -> list[InformacionPsicosocial]:
    return (
        db.query(InformacionPsicosocial)
        .filter(
            InformacionPsicosocial.periodo_espera_id == periodo_espera_id,
            InformacionPsicosocial.fecha_creacion.between(start, end),
        )
        .order_by(desc(InformacionPsicosocial.fecha_creacion))
        .first()
    )


# -- Periodo de Espera -- #
def waiting_period_by_id(db: Session, periodo_id: int) -> Optional[PeriodoEspera]:
    return db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()


def get_waiting_list(
    db: Session, skip: int, limit: int, filters: dict
) -> tuple[list[PeriodoEspera], int]:
    l = (
        db.query(PeriodoEspera)
        .join(PeriodoEspera.paciente)
        .filter(PeriodoEspera.active == True, Paciente.posicion_lista != None)
        .order_by(asc(Paciente.posicion_lista))
    )

    if filters.get("fecha_ingreso_min") and filters["fecha_ingreso_min"] != "null":
        fecha_min = datetime.strptime(filters["fecha_ingreso_min"], "%Y-%m-%d")
        l = l.filter(PeriodoEspera.fecha_inicio_espera >= fecha_min)
    if filters.get("fecha_ingreso_max") and filters["fecha_ingreso_max"] != "null":
        fecha_max = datetime.strptime(filters["fecha_ingreso_max"], "%Y-%m-%d")
        l = l.filter(PeriodoEspera.fecha_inicio_espera <= fecha_max)
    if filters.get("plazo_maximo_cirugia_min") and filters["plazo_maximo_cirugia_min"] != "null":
        plazo_min = datetime.strptime(filters["plazo_maximo_cirugia_min"], "%Y-%m-%d")
        l = l.filter(InformacionMedica.plazo_maximo_cirugia >= plazo_min)
    if filters.get("plazo_maximo_cirugia_max") and filters["plazo_maximo_cirugia_max"] != "null":
        plazo_max = datetime.strptime(filters["plazo_maximo_cirugia_max"], "%Y-%m-%d")
        l = l.filter(InformacionMedica.plazo_maximo_cirugia <= plazo_max)

    total = l.count()
    resultados = l.offset(skip).limit(limit).all()

    return resultados, total

def get_priority_list(db: Session) -> list[PeriodoEspera]:
    return (
        db.query(PeriodoEspera)
        .join(PeriodoEspera.paciente)
        .join(PeriodoEspera.detalle_diagnostico)
        .filter(PeriodoEspera.active == True, Paciente.posicion_lista != None)
        .order_by(asc(Paciente.posicion_lista))
        .all()
    )




# -- Paciente -- #
def pacient_by_period_id(db: Session, periodo_id: int) -> Optional[Paciente]:
    return (
        db.query(Paciente)
        .join(Paciente.periodo_espera)
        .filter(PeriodoEspera.id == periodo_id)
        .first()
    )
