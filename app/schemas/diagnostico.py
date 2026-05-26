from typing import Optional
from pydantic import BaseModel, Field

class TipoCirugiaRead(BaseModel):
    id: int
    codigo: Optional[str] = None
    nombre: Optional[str] = None

    class Config:
        from_attributes = True

class DiagnosticoBase(BaseModel):
    codigo: Optional[str] = Field(None, max_length=255)
    nombre: str = Field(..., min_length=1, max_length=255)
    peso: float = Field(..., ge=0)

class DiagnosticoCreate(DiagnosticoBase):
    tipo_cirugia_id: int

class DiagnosticoUpdate(DiagnosticoBase):
    codigo: Optional[str] = Field(None, max_length=255)
    nombre: Optional[str] = Field(None, min_length=1, max_length=255)
    peso: Optional[float] = Field(None, ge=0)
    tipo_cirugia_id: Optional[int] = None

class DiagnosticoRead(DiagnosticoBase):
    id: int
    tipo_cirugia_id: Optional[int] = None
    tipo_cirugia: TipoCirugiaRead | None = None

    class Config:
        from_attributes = True

