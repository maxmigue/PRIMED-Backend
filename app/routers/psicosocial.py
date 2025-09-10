# File: app/routers/psicosocial.py
# Created: 2025-06-17

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas.psicosocial import InformacionPsicosocialCreate
from app.services.PsicosocialService import PsicosocialService
from app.utils.deps import get_db, get_current_user

router = APIRouter(
    prefix="/psicosocial",
    tags=["psicosocial"],
    dependencies=[Depends(get_current_user)],  # autentica todo el router
)


@router.post("/create/{paciente_id}")
def create_psicosocial(
    paciente_id: int,
    psicosocial: InformacionPsicosocialCreate,
    db: Session = Depends(get_db),
):
    return PsicosocialService(db).create_psicosocial(psicosocial, paciente_id)


@router.put("/update/{id}")
def update_psicosocial(
    id: int,
    psicosocial: InformacionPsicosocialCreate,
    db: Session = Depends(get_db),
):
    return PsicosocialService(db).update_psicosocial(psicosocial, id)


@router.get("/paciente/{paciente_id}")
def get_psicosocial_by_paciente(
    paciente_id: int,
    db: Session = Depends(get_db),
):
    return PsicosocialService(db).get_psicosocial_by_pacient_id(paciente_id)
