# File: app/routers/pacient.py
# Created: 2025-06-09

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import asc
from app.models import Paciente, PeriodoEspera, Usuario
from app.utils.deps import get_db, get_current_user
from app.services.PacienteService import PacientService
from app.schemas.paciente import PacientCreate, AdmisionDateRequest

# Aplicamos autenticación a TODO el router (no cambia la lógica de quién puede acceder)
router = APIRouter(
    prefix="/paciente",
    tags=["paciente"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/general/{id}")
def get_general_info(
    id: int,
    db: Session = Depends(get_db),
):
    return PacientService(db).get_general_info_by_id(id)


@router.get("/label")
def get_pacient_label(
    db: Session = Depends(get_db),
):
    # Pacientes con periodo_espera abierto (fecha_fin_espera = NULL), ordenados por nombre
    rows = (
        db.query(Paciente)
        .join(Paciente.periodo_espera)
        .filter(PeriodoEspera.fecha_fin_espera.is_(None))
        .order_by(asc(Paciente.nombre))
        .all()
    )
    return [{"id": p.id, "rut": p.rut, "nombre": p.nombre} for p in rows]


@router.get("/top")
def get_top_pacients(
    db: Session = Depends(get_db),
):
    return PacientService(db).get_top_pacients()


@router.post("/")
def create_pacient(
    paciente: PacientCreate,
    db: Session = Depends(get_db),
):
    return PacientService(db).agregar_paciente(paciente)


@router.put("/{id}")
def actualizar_paciente(
    id: int,
    paciente: PacientCreate,
    db: Session = Depends(get_db),
):
    return PacientService(db).actualizar_paciente(id, paciente)


@router.get("/admision/{id}")
def get_admision_date(
    id: int,
    db: Session = Depends(get_db),
):
    return PacientService(db).admision_date(id)


@router.put("/admision/{id}")
def update_admision_date(
    id: int,
    admision_date: AdmisionDateRequest,
    db: Session = Depends(get_db),
):
    return PacientService(db).update_admision_date(id, admision_date.admision_date)
