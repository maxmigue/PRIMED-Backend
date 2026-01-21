# File: app\routers\priority.py
# Created: 2025-06-24

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.services import WorstScenarioService
from app.services.SimulationService import SimulationService
from app.services.PriorityService import PriorityService
from app.services.WorstScenarioService import WorstScenarioService
from app.utils.deps import get_db
from typing import Optional
from datetime import datetime
import math
import io
from app.utils.deps import get_current_user
from app.models import Usuario
from app.schemas.diagnostic import ShapExplanationResponse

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

@router.get("/explain/{periodo_id}", response_model=ShapExplanationResponse)
async def explain_prediction(periodo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    result = PriorityService(db).interpretar_puntaje(periodo_id)
    
    # 🔍 Debug: Ver qué contiene result antes de convertirlo
    print("=== ROUTER DEBUG ===")
    print(f"Type of result: {type(result)}")
    print(f"Result keys: {result.keys() if isinstance(result, dict) else 'Not a dict'}")
    if isinstance(result, dict) and 'shap_values' in result:
        print(f"Type of shap_values: {type(result['shap_values'])}")
        print(f"Sample shap_values: {list(result['shap_values'].items())[:3] if isinstance(result['shap_values'], dict) else result['shap_values'][:3]}")
    
    # ✅ Validar y convertir explícitamente a schema Pydantic
    response = ShapExplanationResponse(**result)
    
    print(f"Type of response: {type(response)}")
    print(f"Response shap_values type: {type(response.shap_values)}")
    print(f"Response shap_values sample: {list(response.shap_values.items())[:3] if hasattr(response.shap_values, 'items') else 'Not a dict'}")
    
    return response

@router.get("/simulate/{periodo_id}/{months}")
async def simulate_prediction(periodo_id: int, months: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return SimulationService(db).simular_evolucion(periodo_id, months)

@router.get("/simulate/worst/{periodo_id}/{months}")
async def simulate_prediction(periodo_id: int, months: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return WorstScenarioService(db).simular_peor_escenario(periodo_id, months)

@router.get("/periodos-diagnosticos/{paciente_id}")
def obtener_periodos_con_diagnosticos(
    paciente_id: int,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    """Obtiene todos los periodos activos del paciente con sus diagnósticos y posiciones en la lista"""
    return PriorityService(db).obtener_periodos_diagnosticos_paciente(paciente_id)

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
async def get_select_list(
    page: int = 1, 
    limit: int = 10, 
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db), 
    user: Usuario = Depends(get_current_user)
):
    skip = (page - 1) * limit
    selected_pacients, total = PriorityService(db, user).getSelectedPacient(skip, limit, search)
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
async def get_eliminated_list(
    page: int = 1, 
    limit: int = 10, 
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db), 
    user: Usuario = Depends(get_current_user)
):
    skip = (page - 1) * limit
    selected_pacients, total = PriorityService(db, user).getEliminatedPacient(skip, limit, search)
    total_pages = math.ceil(total / limit) if limit else 1
    current_page = (skip // limit) + 1 if limit else 1
    
    return {
        "data": selected_pacients,
        "total": total,
        "limit": limit,
        "current_page": current_page,
        "total_pages": total_pages,
    }


