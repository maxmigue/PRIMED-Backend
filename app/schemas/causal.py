# File: app\schemas\causal.py
# Created: 2025-07-08

from pydantic import BaseModel
from typing import Optional

class CausalCreate(BaseModel):
    numero: int
    nombre: str
    definicion: str
    
class CausalAsignar(BaseModel):
    periodo_id: Optional[int] = None
    surgery_id: Optional[int] = None
    causal_id: int