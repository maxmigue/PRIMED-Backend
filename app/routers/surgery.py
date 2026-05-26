# File: app\routers\surgery.py
# Created: 2025-06-30

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.utils.deps import get_db
from app.services.SurgeryService import SurgeryService
from app.schemas.causal import CausalAsignar
from datetime import date
from app.utils.deps import get_current_user
from app.models import Usuario

router = APIRouter(prefix="/surgery", tags=["surgery"])


@router.post("/delete")
async def delete_by_surgery(causal: CausalAsignar, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    """
    Elimina una cirugía programada por causal.
    
    Respuesta:
    {
        "success": bool,
        "causal_numero": int,
        "es_retorno": bool,
        "mensaje": str
    }
    """
    result = SurgeryService(db).delete_causal_surgery(causal)
    
    # Retornar respuesta simple (solo datos necesarios, no objetos SQLAlchemy)
    return {
        "success": True,
        "causal_numero": result["causal_numero"],
        "es_retorno": result["es_retorno"],
        "mensaje": "Eliminar realizada exitosamente" if not result["es_retorno"] else "Paciente reincorporado a lista de espera"
    }


@router.post("/create/{periodo_id}/{fecha}")
async def create_surgery(periodo_id: int, fecha: date,  db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return SurgeryService(db).agendar_cirugia(periodo_id, fecha)

@router.put("/reprogramar/{periodo_id}/{fecha}")
async def reprogramar_surgery(periodo_id: int, fecha: date,  db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    return SurgeryService(db).reprogramar_cirugia(periodo_id, fecha)


