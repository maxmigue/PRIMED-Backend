# File: app\routers\report.py
# Created: 2025-07-12

from fastapi import APIRouter, Depends, Query
from typing import Optional
from sqlalchemy.orm import Session
from app.utils.deps import get_db
from app.services.IndicadorService import IndicadorService
from app.utils.deps import get_current_user
from app.models import Usuario


router = APIRouter(prefix="/report", tags=["report"])


@router.get("/tiempo-espera")
async def get_tiempo_espera(
    db: Session = Depends(get_db), medico: Optional[int] = Query(None),
    user: Usuario = Depends(get_current_user)
):
    """Indicador de tiempo de espera actualizado: promedio, mediana y los 15 pacientes que mas han esperado."""
    return IndicadorService(db, user).tiempo_espera_top(medico)


@router.get("/tiempo-espera/{periodo_id}")
async def get_tiempo_espera_by_periodo(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    """Indicador de tiempo de espera actualizado para un paciente en particular.

    Recibe como parametro el id del PeriodoEspera y devuelve un objeto con los
    siguientes datos:

    - nombre
    - rut
    - posicion en la lista de espera
    - tiempo de espera hasta la fecha actual
    """
    return IndicadorService(db).tiempo_espera_by_periodo(periodo_id)


@router.get("/pacientes-superan-tmax")
async def get_pacientes_superan_tmax(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    """Indicador de pacientes que superan el plazo maximo de espera actualizado.

    Devuelve un objeto con los siguientes datos:

    - superan_tmax: cantidad de pacientes que superan el plazo maximo de espera
    - no_superan_tmax: cantidad de pacientes que no superan el plazo maximo de espera
    - total: cantidad total de pacientes con plazo maximo de espera
    """
    return IndicadorService(db).pacientes_superan_tmax()


@router.get("/vulnerabilidad")
async def get_vulnerabilidad_top(mes: int, anio: int, medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    """Indicador de evoluci n de vulnerabilidad actualizado para todos los pacientes.

    Recibe como par metros el mes y el a o y devuelve un objeto con los siguientes datos:

    - pacientes: objeto con los siguientes datos:
        - nombre
        - rut
        - posición en la lista de espera
        - evolución de vulnerabilidad por d a para el mes y a o dados
    - labels: lista de etiquetas para los pacientes de la lista de espera
    """
    return IndicadorService(db, user).evolucion_vulnerabilidad_top(mes, anio, medico)


@router.get("/vulnerabilidad/{periodo_id}")
async def get_vulnerabilidad_by_periodo(
    periodo_id: int, mes: int, anio: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)
):
    """Indicador de evolución de vulnerabilidad actualizado para un paciente en particular.

    Recibe como parámetros el id del PeriodoEspera, el mes y el año y devuelve un objeto con los siguientes datos:
    - nombre
    - rut
    - posición en la lista de espera
    - evolución de vulnerabilidad por día para el mes y año dados
    """
    return IndicadorService(db).evolucion_vulnerabilidad_by_periodo(
        periodo_id, mes, anio
    )


@router.get("/puntuacion")
async def get_puntuacion_top(
    medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)
):
    return IndicadorService(db, user).evolucion_puntuacion_top(medico)


@router.get("/puntuacion/{periodo_id}")
async def get_puntuacion_by_periodo(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return IndicadorService(db).evolucion_puntuacion_periodo(periodo_id)


@router.get("/superan-tmax")
async def get_sobre_tmax(
    medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)
):
    return IndicadorService(db, user).pacientes_superan_tmax(medico)


@router.get("/espera/diagnostico")
async def get_espera_diagnostico(
    medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)
):
    return IndicadorService(db, user).promedio_espera_diagnostico(medico)


@router.get("/cirugias/primed")
async def get_cirugias_primed(
    mes: int, anio: int, medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)
):
    return IndicadorService(db, user).cirugias_programadas_puntaje(mes, anio, medico)


@router.get("/reduccion-sobre-tmax")
async def get_reduccion_sobre_tmax(anio: int, medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return IndicadorService(db, user).reducion_sobre_tmax(anio, medico)


@router.get("/cirugias-suspendidas")
async def get_cirugias_suspendidas(mes: int, anio: int, medico: Optional[int] = None, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return IndicadorService(db).cirugias_suspendidas_primed(mes, anio, medico)
