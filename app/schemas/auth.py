from datetime import datetime
from enum import IntEnum
from pydantic import BaseModel, EmailStr, constr



class Rol(IntEnum):
    directivo = 0                   # Administradores/Directivos del hospital
    admin = 1                       # Administradores
    apoyo_directivo = 2             # Equipo de Gestión de Apoyo a los Directivos
    enfermero_a = 3                 # Enfermero/a
    jefe_otorrinolaringologia = 4   # Jefe Médico Otorrino
    medico = 5                      # Médico Otorrino
    paciente = 6                    # Paciente (si lo quieres incluir)
    
# ---------- auth ----------
class Token(BaseModel):
    access_token: str
    token_type:   str = "bearer"

class UsuarioRead(BaseModel):
    nombre: str
    email: str
    # otros campos...

    model_config = {
        "from_attributes": True
    }
    
class UsuarioCreate(BaseModel):
    nombre: str
    rut: str
    telefono: str
    email: str
    rol: int
    
    
