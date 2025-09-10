# File: app\routers\data.py
# Created: 2025-08-20

from fastapi import APIRouter, UploadFile, File, Depends
from app.utils.deps import get_db
from sqlalchemy.orm import Session

from openpyxl import load_workbook
from app.services.DataLoad import DataLoad

router = APIRouter(prefix="/data", tags=["data"])


@router.post("/load-pacientes")
async def load_data(file: UploadFile = File(...), db: Session = Depends(get_db)):
        
    contents = await file.read()
    DataLoad(db).cargar_datos(contents)

    # No devolver nada (respuesta vacía)
    return {"status": "Archivo procesado, revisa la consola"}

    """
    ['Nombre', 'Rut', 'DV', 'Paciente', 'Edad', 'Sexo', 
    'Diagnosticos', 'Patologias', 'Disminucion Habilidad Estudiar', 
    'Disminucion Habilidad Trabajar', 'Disminucion Actividades Domesticas', 
    'Necesita Cuidador', 'Responsable Cuidado', 'Dificultad Traslado', 
    'Residencia', 'Estaba Lista de Espera', 'Tiempo Lista de Espera', 
    'Equipo Especial', 'Insumo Especial', 'Cirugía Larga ', 
    'Cama Cuidado Critico', 'Trastorno Sueño', 'Dolor EVA', 
    'Otras Limitaciones', 'Hallazgos Anormales', 'Progresión Severidad', 
    'Mejora Cirugia', 'Desarrollo Comorbilidades', 'Plazo Maximo Cirugia', 
    'Urgencia Relativa', 'Fecha ingreso Lista de Espera']
    """
