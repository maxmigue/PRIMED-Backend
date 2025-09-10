# File: app\utils\enums.py
# Created: 2025-07-22
from enum import IntEnum

class UserType(IntEnum):
    DIRECTIVO = 0                   # Administradores/Directivos del hospital
    ADMINISTADOR = 1                # Administradores
    APOYO_DIRECTIVO = 2             # Equipo de Gestión de Apoyo a los Directivos
    ENFERMERO_A = 3                 # Enfermero/a
    JEFE_OTORRINOLARINGOLOGIA = 4   # Jefe Médico Otorrino
    MEDICO = 5                      # Médico Otorrino
