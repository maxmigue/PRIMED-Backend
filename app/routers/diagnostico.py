from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.utils.deps import get_db, require_role
from app.schemas.auth import Rol
from app.schemas.diagnostico import DiagnosticoCreate, DiagnosticoRead, DiagnosticoUpdate, TipoCirugiaRead
from app.services.DiagnosticoService import DiagnosticoService
from sqlalchemy.exc import NoResultFound

router = APIRouter(prefix="/diagnosticos", tags=["diagnosticos"])

@router.post("/", response_model=DiagnosticoRead, status_code=status.HTTP_201_CREATED)
def create_diagnostico(
    diagnostico: DiagnosticoCreate,
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia))
):
    try:
        service = DiagnosticoService(db)
        return service.create_diagnostico(diagnostico)
    except NoResultFound as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/", response_model=list[DiagnosticoRead])
def get_all_diagnosticos(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia, Rol.medico, Rol.enfermero_a))
):
    service = DiagnosticoService(db)
    return service.get_all_diagnosticos(skip=skip, limit=limit)

@router.get("/{diagnostico_id}", response_model=DiagnosticoRead)
def get_diagnostico_by_id(
    diagnostico_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia, Rol.medico, Rol.enfermero_a))
):
    try:
        service = DiagnosticoService(db)
        return service.get_diagnostico_by_id(diagnostico_id)
    except NoResultFound as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.patch("/{diagnostico_id}", response_model=DiagnosticoRead)
def update_diagnostico(
    diagnostico_id: int,
    diagnostico: DiagnosticoUpdate,
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia))
):
    try:
        service = DiagnosticoService(db)
        return service.update_diagnostico(diagnostico_id, diagnostico)
    except NoResultFound as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.delete("/{diagnostico_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diagnostico(
    diagnostico_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia))
):
    try:
        service = DiagnosticoService(db)
        service.delete_diagnostico(diagnostico_id)
    except NoResultFound as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@router.post("/{diagnostico_id}/tipos-cirugia/{tipo_cirugia_id}", response_model=DiagnosticoRead)
def add_tipo_cirugia(
    diagnostico_id: int,
    tipo_cirugia_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia))
):
    try:
        service = DiagnosticoService(db)
        return service.add_tipo_cirugia(diagnostico_id, tipo_cirugia_id)
    except NoResultFound as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.delete("/{diagnostico_id}/tipos-cirugia/{tipo_cirugia_id}", response_model=DiagnosticoRead)
def remove_tipo_cirugia(
    diagnostico_id: int,
    tipo_cirugia_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia))
):
    try:
        service = DiagnosticoService(db)
        return service.remove_tipo_cirugia(diagnostico_id, tipo_cirugia_id)
    except NoResultFound as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/tipo-cirugias/", response_model=list[TipoCirugiaRead])
def get_all_tipo_cirugias(
    db: Session = Depends(get_db),
    _: bool = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia, Rol.medico, Rol.enfermero_a))
):
    service = DiagnosticoService(db)
    return service.get_all_tipo_cirugias()

