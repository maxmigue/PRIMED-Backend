# File: app\schemas\causal.py
# Created: 2025-07-08

from pydantic import BaseModel
from typing import Optional
from datetime import date

class CausalCreate(BaseModel):
    numero: int
    nombre: str
    definicion: str
    
class CausalResponse(BaseModel):
    id: int
    numero: int
    nombre: str
    definicion: Optional[str] = None
    
class CausalAsignar(BaseModel):
    periodo_id: Optional[int] = None
    surgery_id: Optional[int] = None
    causal_id: int
    fecha_evento: Optional[date] = None