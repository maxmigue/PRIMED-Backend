from typing import Optional
from pydantic import BaseModel, Field

class TipoCirugiaRead(BaseModel):
    id: int
    codigo: Optional[str] = None
    nombre: Optional[str] = None

    class Config:
        from_attributes = True

class DiagnosticoTipoCirugiaRead(BaseModel):
    id: int
    tipo_cirugia: TipoCirugiaRead

    class Config:
        from_attributes = True

class DiagnosticoBase(BaseModel):
    codigo: Optional[str] = Field(None, max_length=255)
    nombre: str = Field(..., min_length=1, max_length=255)
    peso: float = Field(..., ge=0)

class DiagnosticoCreate(DiagnosticoBase):
    tipos_cirugia_ids: list[int] = []

class DiagnosticoUpdate(BaseModel):
    codigo: Optional[str] = Field(None, max_length=255)
    nombre: Optional[str] = Field(None, min_length=1, max_length=255)
    peso: Optional[float] = Field(None, ge=0)
    tipos_cirugia_ids: Optional[list[int]] = None

class DiagnosticoRead(DiagnosticoBase):
    id: int
    tipos_cirugia: list[DiagnosticoTipoCirugiaRead] = []

    class Config:
        from_attributes = True

