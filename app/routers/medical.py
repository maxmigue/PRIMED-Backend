# File: app/routers/medical.py
# Created: 2025-06-17

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.utils.deps import get_db, get_current_user
from app.services.MedicalService import MedicalService
from app.schemas.medical import InformacionMedicaCreate

router = APIRouter(
    prefix="/medical",
    tags=["medical"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/paciente/{paciente_id}")
def get_medical_by_pacient(
    paciente_id: int,
    db: Session = Depends(get_db),
):
    return MedicalService(db).get_medical_by_pacient_id(paciente_id)


@router.post("/create/{paciente_id}")
def create_medical(
    paciente_id: int,
    medical: InformacionMedicaCreate,
    db: Session = Depends(get_db),
):
    return MedicalService(db).create_medical(medical, paciente_id)


@router.put("/update/{id}")
def update_medical(
    id: int,
    medical: InformacionMedicaCreate,
    db: Session = Depends(get_db),
):
    return MedicalService(db).update_medical(medical, id)
