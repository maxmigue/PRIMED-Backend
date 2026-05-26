import pandas as pd


CVW = {
    "sever": 10.00, # Progresión y Severidad de la Enfermedad
    "urg": 7.00,    # Urgencia Relativa
    "jclin": 6.66,  # Tiempo máximo de espera
    "tsuen": 5.00,  # Trastorno del sueno
    "pis": 7.33,    # Probabilidad de mejora con cirugía
    "com": 9.00,    # Probabilidad de desarrollar comorbilidades sin cirugía
    "hanor": 7.00,  # Hallazgos anormales en la zona afectada
    "diag": 9.33,   # Diagnóstico de ingreso a lista de espera
    "opat": 6.00,   # Otras patologías adicionales
    "olim": 7.66,   # Otras limitaciones funcionales
    "psca": 6.33,   # Escala EVA del dolor (Dolor)
    "crit": 3.66,   # Requiere cama de cuidados críticos
    "tlist": 5.66,  # Tiempo en lista de espera quirúrgica
}

PVW = {
    "dest": 6.66,   # Disminuida condición o habilidad para estudiar 
    "dtrab": 8.00,  # Disminuida condición o habilidad para trabajar
    "lfam": 7.33,   # Limitación para realizar actividades domésticas y familiares
    "ncuid": 3.00,  # Paciente necesita cuidador
    "rcuid": 3.66,  # Pacientes es responsable en el cuidado de terceros
    "dtras": 2.66,  # Dificultad para trasladarse desde y hacia el Hospital
    "acc": 4.00,    # Lugar donde vive el paciente
}

INDICATOR_RANGE = {
    # Clinico ---------------------------------- #
    "sever": [2.67, 3.00, 6.33, 7.33, 9.33, 9.67],
    "urg":   [3.33, 4.00, 6.33, 7.00, 9.33, 10.00],
    "jclin": [2.67, 3.00, 5.00, 6.67, 8.67, 9.00],
    "tsuen": [2.00, 2.00, 2.00, 3.67, 3.67, 5.33],
    "pis":   [2.33, 4.00, 5.67, 5.67, 5.67, 5.67],
    "com":   [3.33, 5.33, 7.67, 8.00, 8.67, 9.00],
    "hanor": [3.33, 3.67, 5.67, 6.00, 9.00, 9.33],
    "diag":  [3.33, 3.33, 5.33, 5.33, 7.33, 7.33],
    "opat":  [3.33, 3.33, 5.00, 5.00, 6.67, 6.67],
    "olim":  [2.67, 3.00, 5.67, 6.00, 8.33, 8.67],
    "psca":  [7.33, 7.67, 8.00, 8.33, 8.67, 9.00],
    "crit":  [8.67, 8.67, 8.67, 8.67, 8.67, 8.67],
    "tlist": [3.67, 4.00, 6.00, 6.33, 8.33, 8.67],
    # Psicosocial ------------------------------ #
    "dest":  [2.00, 2.00, 4.00, 5.67, 7.67, 7.67],
    "dtrab": [2.00, 2.00, 4.00, 5.67, 7.67, 7.67],
    "lfam":  [2.00, 2.00, 4.67, 5.00, 7.33, 7.67],
    "ncuid": [2.00, 2.00, 2.00, 2.00, 3.67, 5.33],
    "rcuid": [2.00, 2.00, 2.00, 2.00, 3.67, 5.33],
    "dtras": [1.67, 1.67, 1.67, 1.67, 3.33, 5.00],
    "acc":   [1.67, 1.67, 1.67, 1.67, 3.33, 5.00],
}


VARS = 20

def comorbilityConstant(n: int) -> float:
    if n == 0:
        return 0
    if n == 1:
        return 1.25
    if n == 2:
        return 2.5
    return 3.75
    
def diagnosticConstant(n: int) -> int:
    if n == 1:
        return 1.25  # Constante C_1 == 1: 1,25
    if n == 2:
        return 2.5  # Constante C_2 == 2: 2,5

    return 3.75  # Constante C_3 >= 3: 3,75

class ROLES:
    DIRECTIVO = 0            # "Directivo"
    ADMINISTRADOR = 1        # "Administador"
    APOYO = 2                # "Apoyo Directivo"
    ENFERMERO = 3            # "Enfermero/a"
    JEFE = 4                 # "Jefe de Otorrinolaringología"
    MEDICO = 5               # "Médico"

# ======================== CAUSALES DE SALIDA ========================
# Conjunto de números de causales que permiten RETORNO A LISTA DE ESPERA
# (sin cierre de período, preservando información y tiempos)
# Se obtienen dinámicamente de la BD (tabla Causales_Eliminacion)
CAUSALES_RETORNO_NUMEROS = {15}

# Parámetros de normalización (Min-Max values)
NORMALIZATION_MIN = pd.Series({
    "Sever": 0,
    "Urg": 0,
    "JClin": 1,
    "Tsuen": 0,
    "Tlist": 0,
    "Pis": 0,
    "Dest": 0,
    "Com": 0,
    "Lfam": 0,
    "Hanor": 0,
    "Opat": 0,
    "Diag": 1,
    "Olim": 0,
    "Ncuid": 0,
    "Rcuid": 0,
    "Dolor": 0,
    "Dtrab": 0,
    "Acc": 0,
    "Dtras": 0,
    "Ccrit": 0
})

NORMALIZATION_MAX = pd.Series({
    "Sever": 2,
    "Urg": 10,
    "JClin": 1095,
    "Tsuen": 2,
    "Tlist": 552,
    "Pis": 2,
    "Dest": 2,
    "Com": 2,
    "Lfam": 2,
    "Hanor": 2,
    "Opat": 4,
    "Diag": 45,
    "Olim": 2,
    "Ncuid": 2,
    "Rcuid": 2,
    "Dolor": 10,
    "Dtrab": 2,
    "Acc": 2,
    "Dtras": 2,
    "Ccrit": 1
})