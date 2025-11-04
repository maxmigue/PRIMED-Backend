# File: app\routers\priority.py
# Created: 2025-06-24

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.services.SimulationService import SimulationService
from app.services.PriorityService import PriorityService
from app.utils.deps import get_db
from typing import Optional
from datetime import datetime
import math
import io
from app.utils.deps import get_current_user
from app.models import Usuario

router = APIRouter(prefix="/priority", tags=["priority"])

@router.post("/static/calculator/{periodo_id}")
async def get_priority_list(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return PriorityService(db).calcular_puntaje_estatico(periodo_id)

@router.post("/list/refresh")
async def get_priority_list(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return PriorityService(db).actualizar_lista_priorizada()

@router.post("/predict/refresh")
async def refresh_predictions(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return PriorityService(db).actualizar_lista_prediccion()

@router.get("/explain/{periodo_id}")
async def explain_prediction(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return PriorityService(db).interpretar_puntaje(periodo_id)

@router.get("/simulate/{periodo_id}/{months}")
async def simulate_prediction(periodo_id: int, months: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return SimulationService(db).simular_evolucion(periodo_id, months)

@router.get("/list")
async def get_priority_list(
    page: int = 1, 
    limit: int = 10, 
    db: Session = Depends(get_db),
    fecha_ingreso_min: Optional[str] = Query(None),
    fecha_ingreso_max: Optional[str] = Query(None),
    plazo_maximo_cirugia_min: Optional[str] = Query(None),
    plazo_maximo_cirugia_max: Optional[str] = Query(None),
    search: Optional[str] = Query(None),  # 👈 nuevo parámetro
    user: Usuario = Depends(get_current_user)
):
    filters = {
        "fecha_ingreso_min": fecha_ingreso_min,
        "fecha_ingreso_max": fecha_ingreso_max,
        "plazo_maximo_cirugia_min": plazo_maximo_cirugia_min,
        "plazo_maximo_cirugia_max": plazo_maximo_cirugia_max,
        "search": search  # 👈 se pasa al servicio
    }
    
    return PriorityService(db, user).get_priority_list(page, limit, filters)


@router.get("/list/export")
async def get_csv_priority_list(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    
    output = PriorityService(db).getPriorityListCSV()
    encoded_csv = output.getvalue().encode("utf-8-sig")
    return StreamingResponse(
        io.BytesIO(encoded_csv),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=priority_list_{datetime.now().date()}.csv"}
    )


@router.get("/detail/{id}")
async def get_details_by_periodo_id(id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    diagnosticos, patologias, equipo, insumo, detalle = PriorityService(db).getDetails(id)
    return {
        "diagnosticos": diagnosticos,
        "patologias": patologias,
        "equipo": equipo,
        "insumo": insumo,
        "detalle": detalle
    }
 
    
@router.get("/list/selected")
async def get_select_list(page: int = 1, limit: int = 10, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    skip = (page - 1) * limit
    selected_pacients, total = PriorityService(db, user).getSelectedPacient(skip, limit)
    total_pages = math.ceil(total / limit) if limit else 1
    current_page = (skip // limit) + 1 if limit else 1
    
    return {
        "data": selected_pacients,
        "total": total,
        "limit": limit,
        "current_page": current_page,
        "total_pages": total_pages,
    }
    

@router.get("/list/eliminated")
async def get_eliminated_list(page: int = 1, limit: int = 10, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    skip = (page - 1) * limit
    selected_pacients, total = PriorityService(db, user).getEliminatedPacient(skip, limit)
    total_pages = math.ceil(total / limit) if limit else 1
    current_page = (skip // limit) + 1 if limit else 1
    
    return {
        "data": selected_pacients,
        "total": total,
        "limit": limit,
        "current_page": current_page,
        "total_pages": total_pages,
    }
    

