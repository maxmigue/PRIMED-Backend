# File: app\schemas\diagnostic.py
# Created: 2025-06-17

from pydantic import BaseModel
from typing import List

class UpdateDiagnosticoRequest(BaseModel):
    diagnosticos: List[int]
    detalle: str
    
class DiagnosticCreate(BaseModel):
    nombre: str
    peso: int