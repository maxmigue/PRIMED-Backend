# File: app\routers\diagnostic.py
# Created: 2025-06-17

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional
from app.utils.deps import get_db
from app.services.DiagnosticService import DiagnosticService
from app.schemas.diagnostic import UpdateDiagnosticoRequest, DiagnosticCreate, TipoCirugiaResponse, DiagnosticResponse
from app.utils.deps import get_current_user
from app.models import Usuario

router = APIRouter(prefix="/diagnostico", tags=["diagnostico"])

@router.get("", response_model=list[DiagnosticResponse])
async def get_diagnostic(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).listar_diagnosticos()

@router.get("/paciente/{paciente_id}")
async def get_diagnostic_by_pacient(paciente_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).get_diagnostic_by_pacient_id(paciente_id)

@router.get("/periodo/{periodo_id}")
async def get_diagnostic_by_periodo(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).get_diagnostic_by_periodo_id(periodo_id)

@router.get("/detalle/paciente/{paciente_id}")
async def get_detail_diagnostic_by_pacient(paciente_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).get_detail_diagnostic_by_pacient_id(paciente_id)

@router.get("/detalle/periodo/{periodo_id}")
async def get_detail_diagnostic_by_periodo(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).get_detail_diagnostic_by_periodo_id(periodo_id)

@router.put("/paciente/{paciente_id}")
async def update_diagnostic_by_pacient(paciente_id: int, diagnosticos: UpdateDiagnosticoRequest, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).update_diagnostic_by_pacient_id(paciente_id, diagnosticos)

@router.put("/periodo/{periodo_id}")
async def update_diagnostic_by_periodo(periodo_id: int, diagnosticos: UpdateDiagnosticoRequest, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).update_diagnostic_by_periodo_id(periodo_id, diagnosticos)

@router.get("/tipo-cirugia/{diagnostico_id}", response_model=Optional[TipoCirugiaResponse])
async def get_tipo_cirugia_by_diagnostico(diagnostico_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).get_tipo_cirugia_by_diagnostico_id(diagnostico_id)

@router.post("/create", response_model=DiagnosticResponse)
async def create_diagnostic(diagnostico: DiagnosticCreate, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return DiagnosticService(db).agregar_diagnostico(diagnostico)

