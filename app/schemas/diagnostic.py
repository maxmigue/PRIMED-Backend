# File: app\schemas\diagnostic.py
# Created: 2025-06-17

from pydantic import BaseModel
from typing import List, Dict, Union

class UpdateDiagnosticoRequest(BaseModel):
    diagnosticos: List[int]
    detalle: str
    
class DiagnosticCreate(BaseModel):
    nombre: str
    peso: int

# ✅ Schema para respuesta SHAP
class ShapExplanationResponse(BaseModel):
    features: List[str]  # Array de nombres de features
    shap_values: Dict[str, float]  # Diccionario feature -> SHAP value
    X: Dict[str, Union[float, int, str]]  # Diccionario feature -> valor real
    
    class Config:
        # Forzar que los arrays se serialicen correctamente
        json_encoders = {
            list: lambda v: list(v) if hasattr(v, '__iter__') else v
        }