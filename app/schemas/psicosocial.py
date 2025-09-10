from pydantic import BaseModel

class InformacionPsicosocialCreate(BaseModel):
    dificultad_traslado: int
    disminucion_actividad_domestica: int
    disminucion_habilidad_estudiar: int
    disminucion_habilidad_trabajar: int
    necesita_cuidador: int
    residencia: int
    responsable_cuidado: int