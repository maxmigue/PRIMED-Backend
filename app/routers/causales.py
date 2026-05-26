# File: app\routers\causales.py
# Created: 2025-07-08

# Importaciones necesarias de FastAPI y SQLAlchemy
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session
from app.schemas.causal import CausalCreate
from app.services.CausalesService import CausalesService
from app.utils.deps import get_db
from app.utils.deps import get_current_user
from app.models import Usuario


# Creamos un router con prefijo "/causales" y etiqueta "causales"
router = APIRouter(prefix="/causales", tags=["causales"])


# Ruta GET para listar todas las causales
@router.get("/index")
async def get_causales(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    service = CausalesService(db)  # Se instancia el servicio con la sesión de BD
    
    return service.listar_causales()


# Ruta GET para obtener solo los labels (id, número, nombre) de causales desde catálogo estándar
@router.get("/labels")
async def get_causales_labels(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    service = CausalesService(db)
    return service.obtener_label_causal()


# Ruta PUT para actualizar una causal por su ID (puede no estar soportada si se usan causales hardcodeadas)
@router.put("/update/{id}")
async def update_causal(id: int, causal: CausalCreate, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    service = CausalesService(db)
    actualizado = service.actualizar_causal(
        id, causal
    )  # Llama al servicio para actualizar
    if not actualizado:  # Si no existe la causal, devolver error 404
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Causal no encontrada"
        )
    return actualizado  # Devuelve la causal actualizada


# Ruta DELETE para eliminar una causal por su ID
@router.delete("/delete/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_causal(id: int, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    service = CausalesService(db)
    eliminado = service.eliminar_causal(id)
    if not eliminado:  # Si no existe, lanzar 404
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Causal no encontrada"
        )
    # 204 No Content: no se devuelve body, solo el código de estado
    return


# Ruta POST para crear una nueva causal
@router.post("/create", status_code=status.HTTP_201_CREATED)
async def create_causal(causal: CausalCreate, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    service = CausalesService(db)
    return service.agregar_causal(causal)  # Devuelve la nueva causal creada

