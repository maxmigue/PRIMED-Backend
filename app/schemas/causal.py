# File: app\schemas\causal.py
# Created: 2025-07-08

from pydantic import BaseModel

class CausalCreate(BaseModel):
    numero: int
    nombre: str
    definicion: str
    
class CausalAsignar(BaseModel):
    surgery_id: int
    causal_id: int