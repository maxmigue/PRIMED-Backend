# File: app/routers/pacient.py
# Created: 2025-06-09

from fastapi import APIRouter, Depends, Body, HTTPException, status, Path
from sqlalchemy.orm import Session
from sqlalchemy import asc
from app.models import Paciente, PeriodoEspera, Usuario, MedicoPeriodoEspera
from app.utils.deps import get_db, get_current_user, require_role, Rol
from app.services.PacienteService import PacientService
from app.schemas.paciente import (
    PacientCreate, 
    AdmisionDateRequest, 
    PeriodoEsperaCreate,
    PeriodoEsperaCerrar,
    PeriodoEsperaResponse
)
from sqlalchemy.orm import Session

# Aplicamos autenticación a TODO el router (no cambia la lógica de quién puede acceder)
router = APIRouter(
    prefix="/paciente",
    tags=["paciente"],
)


@router.get("/general/{id}")
def get_general_info(
    id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).get_general_info_by_id(id)


@router.get("/label")
def get_pacient_label(
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    # Base: pacientes con periodo_espera abierto
    q = db.query(Paciente.id, Paciente.rut, Paciente.nombre)
    if user.rol == Rol.medico:
        q = q.join(MedicoPeriodoEspera).filter(MedicoPeriodoEspera.medico_id == user.id)
    rows = q.order_by(asc(Paciente.nombre)).all()
    return [{"id": id, "rut": rut, "nombre": nombre} for id, rut, nombre in rows]


@router.get("/top")
def get_top_pacients(
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).get_top_pacients()


@router.post("/")
def create_pacient(
    paciente: PacientCreate,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).agregar_paciente(paciente)


@router.put("/{id}")
def actualizar_paciente(
    id: int,
    paciente: PacientCreate,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).actualizar_paciente(id, paciente)


@router.get("/admision/{id}")
def get_admision_date(
    id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).admision_date(id)


@router.put("/admision/{id}")
def update_admision_date(
    id: int,
    admision_date: AdmisionDateRequest,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).update_admision_date(id, admision_date.admision_date)


@router.put("/{id}/medico", status_code=status.HTTP_204_NO_CONTENT)
def update_medico(
    id: int = Path(..., gt=0),
    medico_id: int = Body(..., embed=True),  # espera {"medico_id": 123}
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia)),
):
    try:
        PacientService(db).update_medico(id, medico_id)
    except Exception:
        raise HTTPException(status_code=400, detail="No se pudo asignar el médico")
    return  # 204 No Content


@router.get("/historial/{id}")
def get_historial(
    id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    return PacientService(db).get_historial(id)


# ========== ENDPOINTS PARA MÚLTIPLES PERIODOS DE ESPERA ==========

@router.get("/{paciente_id}/periodos")
def listar_periodos_paciente(
    paciente_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Lista todos los periodos de espera de un paciente (activos e inactivos)"""
    result = PacientService(db).listar_periodos_paciente(paciente_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return result


@router.get("/{paciente_id}/patologias-historicas")
def obtener_patologias_historicas(
    paciente_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Obtiene todas las patologías únicas que el paciente ha tenido en todos sus periodos"""
    result = PacientService(db).obtener_patologias_historicas_paciente(paciente_id)
    return result


@router.get("/{paciente_id}/periodos/activos")
def obtener_periodos_activos(
    paciente_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Obtiene todos los periodos de espera activos de un paciente"""
    result = PacientService(db).obtener_periodos_activos(paciente_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return result


@router.post("/{paciente_id}/periodo", status_code=status.HTTP_201_CREATED)
def crear_nuevo_periodo(
    paciente_id: int,
    periodo: PeriodoEsperaCreate,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Crea un nuevo periodo de espera para un paciente existente"""
    result = PacientService(db).crear_nuevo_periodo(paciente_id, periodo)
    if result is None:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return result


@router.put("/periodo/{periodo_id}/cerrar")
def cerrar_periodo(
    periodo_id: int,
    cierre: PeriodoEsperaCerrar,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Cierra un periodo de espera específico"""
    result = PacientService(db).cerrar_periodo(periodo_id, cierre)
    if result is None:
        raise HTTPException(status_code=404, detail="Periodo no encontrado")
    return result


@router.get("/periodo/{periodo_id}/informacion-medica")
def obtener_info_medica_por_periodo(
    periodo_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Obtiene toda la información médica de un periodo específico"""
    result = PacientService(db).obtener_info_medica_por_periodo(periodo_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Periodo no encontrado")
    return result


@router.get("/periodo/{periodo_id}/informacion-psicosocial")
def obtener_info_psicosocial_por_periodo(
    periodo_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Obtiene toda la información psicosocial de un periodo específico"""
    result = PacientService(db).obtener_info_psicosocial_por_periodo(periodo_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Periodo no encontrado")
    return result


@router.put("/periodo/{periodo_id}/informacion-medica")
def actualizar_info_medica_por_periodo(
    periodo_id: int,
    info_medica: dict = Body(...),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Actualiza la información médica de un periodo específico"""
    result = PacientService(db).actualizar_info_medica_por_periodo(periodo_id, info_medica)
    if result is None:
        raise HTTPException(status_code=404, detail="Periodo no encontrado")
    return result


@router.put("/{paciente_id}/informacion-psicosocial")
def actualizar_info_psicosocial_paciente(
    paciente_id: int,
    info_psicosocial: dict = Body(...),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """Actualiza la información psicosocial del paciente (aplica a todos los periodos)"""
    result = PacientService(db).actualizar_info_psicosocial_paciente(paciente_id, info_psicosocial)
    if result is None:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    return result

