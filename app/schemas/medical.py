from pydantic import BaseModel
from datetime import datetime


class InformacionMedicaCreate(BaseModel):
    cirugia_larga: bool
    cama_cuidado_critico: bool
    trastorno_sueno: int
    dolor_eva: int
    otras_limitaciones: int
    hallazgos_anormales: int
    progresion_severidad: int
    mejora_cirugia: int
    desarrollo_comorbilidades: int
    urgencia_relativa: int
    insumo_especial: str
    equipo_especial: str
    plazo_maximo_cirugia: datetime
    
    
