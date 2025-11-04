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

# Parámetros de normalización 
NORMALIZATION_MEAN = pd.Series({
    "Sever": 1.212903,
    "Urg": 6.251613,
    "JClin": 110.696774,
    "Tsuen": 0.890323,
    "Tlist": 316.225806,
    "Pis": 1.361290,
    "Dest": 1.412903,
    "Com": 1.090323,
    "Lfam": 1.116129,
    "Hanor": 1.174194,
    "Opat": 0.690429,
    "Diag": 9.716611,
    "Olim": 1.238710,
    "Ncuid": 1.329032,
    "Rcuid": 1.432258,
    "Dolor": 6.483871,
    "Dtrab": 0.929032,
    "Acc": 0.709677,
    "Dtras": 1.393548,
    "Ccrit": 0.554839
})

NORMALIZATION_STD = pd.Series({
    "Sever": 0.755818,
    "Urg": 1.857220,
    "JClin": 74.317970,
    "Tsuen": 0.679646,
    "Tlist": 175.714887,
    "Pis": 0.692106,
    "Dest": 0.691198,
    "Com": 0.776002,
    "Lfam": 0.711271,
    "Hanor": 0.722086,
    "Opat": 0.976190,
    "Diag": 14.128228,
    "Olim": 0.712448,
    "Ncuid": 0.547837,
    "Rcuid": 0.570023,
    "Dolor": 2.268803,
    "Dtrab": 0.790444,
    "Acc": 0.821526,
    "Dtras": 0.575436,
    "Ccrit": 0.498595
})