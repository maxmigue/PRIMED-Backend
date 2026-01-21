from pydantic import BaseModel, EmailStr
from datetime import date, datetime
from typing import Optional


class PacientLabel(BaseModel):
    pass


class PacientPaginate(BaseModel):
    
    pass

class PriorityPacitent(BaseModel):
    id: int
    posicion_lista: int
    nombre: str
    edad: int
    ficha_clinica: int
    rut: str
    telefono: str
    sexo: str


class Pacient(BaseModel):
    id: int
    posicion_lista: int
    nombre: str
    edad: int
    ficha_clinica: int
    rut: str
    telefono: str
    sexo: str

class PacientCreate(BaseModel):
    edad: int
    fichaClinica: int
    nombre: str
    rut: str
    genero: str
    telefono: str
    fecha_inicio_espera: Optional[date] = None
    medico_tratante: Optional[int] = None
    patologias: list[int]
    
    
class AdmisionDateRequest(BaseModel):
    admision_date: date


class PeriodoEsperaCreate(BaseModel):
    """Schema para crear un nuevo periodo de espera para un paciente"""
    fecha_inicio_espera: Optional[date] = None
    medico_tratante: Optional[int] = None
    patologias: Optional[list[int]] = []
    detalle: Optional[str] = None
    diagnosticos: Optional[list[int]] = []  # 🔹 Agregar diagnósticos
    informacion_medica: Optional[dict] = None
    informacion_psicosocial: Optional[dict] = None  # 🔹 Agregar info psicosocial


class PeriodoEsperaCerrar(BaseModel):
    """Schema para cerrar un periodo de espera"""
    causal: str
    detalle: Optional[str] = None
    fecha_fin_espera: Optional[datetime] = None


class PeriodoEsperaResponse(BaseModel):
    """Schema de respuesta para un periodo de espera"""
    id: int
    paciente_id: int
    posicion_lista: Optional[int]
    active: bool
    ingreso_score: Optional[float]
    fecha_inicio_espera: datetime
    fecha_fin_espera: Optional[datetime]
    detalle: Optional[str]
    causal: Optional[str]
    fecha_salida: Optional[datetime]
