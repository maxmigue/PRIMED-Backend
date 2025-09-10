from pydantic import BaseModel, EmailStr
from datetime import date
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
    