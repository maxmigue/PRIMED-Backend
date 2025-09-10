# File: app\routers\patology.py
# Created: 2025-08-09

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.schemas.patologia import PatologyRead, PatologyCreate
from app.services.PatologiaService import PatologiaService
from app.utils.deps import get_db, get_current_user

router = APIRouter(
    prefix="/patologia",
    tags=["patologia"],
    dependencies=[Depends(get_current_user)],  # autentica todas las rutas
)


@router.get("/", response_model=list[PatologyRead])
def listar_patologias(db: Session = Depends(get_db)):
    return PatologiaService(db).listar_patologias()


@router.post("/", response_model=PatologyRead)
def agregar_patologia(
    patologia: PatologyCreate,
    db: Session = Depends(get_db),
):
    return PatologiaService(db).agregar_patologia(patologia)
