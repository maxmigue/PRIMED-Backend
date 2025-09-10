# File: app\services\DataLoad.py
# Created: 2025-08-20

from sqlalchemy.orm import Session
from app.models import (
    Paciente,
    PeriodoEspera,
    DetallePacientePatologia,
    Patologia,
    Diagnostico,
    DetalleDiagnostico,
    InformacionMedica,
    InformacionPsicosocial,
)
import pandas as pd
from io import BytesIO
from datetime import date, datetime, timedelta


class DataLoad:

    def __init__(self, db: Session):
        self.db = db

    def cargar_paciente(self, row: dict):
        # Crear paciente
        paciente = Paciente(
            nombre=row["Nombre"],
            edad=row["Edad"],
            rut=str(row["Rut"]) + "-" + str(row["DV"]),
            genero=row["Sexo"],
            ficha_clinica=str(row["Ficha Clinica"]),
            telefono=str(row["Telefono"]),
        )

        # Crear periodo de espera y vincular con paciente
        periodo = PeriodoEspera(
            active=True,
            fecha_inicio_espera=row["Fecha ingreso Lista de Espera"].date(),
            paciente=paciente,  # vinculación
        )

        # Crear información médica vinculada al periodo
        info_medica = InformacionMedica(
            fecha_creacion=row["Fecha ingreso Lista de Espera"].date(),
            equipo_especial=row["Equipo Especial"],
            insumo_especial=row["Insumo Especial"],
            cirugia_larga=False if row["Cirugía Larga "] == 1 else True, 
            cama_cuidado_critico=False if row["Cama Cuidado Critico"] == 1 else True,
            trastorno_sueno=row["Trastorno Sueño"],
            dolor_eva=row["Dolor EVA"],
            otras_limitaciones=row["Otras Limitaciones"],
            hallazgos_anormales=row["Hallazgos Anormales"],
            progresion_severidad=row["Progresión Severidad"],
            mejora_cirugia=row["Mejora Cirugia"],
            desarrollo_comorbilidades=row["Desarrollo Comorbilidades"],
            urgencia_relativa=row["Urgencia Relativa"],
            plazo_maximo_cirugia=row["Fecha ingreso Lista de Espera"].date()
            + timedelta(days=int(row["Plazo Maximo Cirugia"])),
            periodo_espera=periodo,  # vinculación
        )

        # Crear información psicosocial vinculada al periodo
        info_psicosocial = InformacionPsicosocial(
            fecha_creacion=row["Fecha ingreso Lista de Espera"].date(),
            disminucion_habilidad_estudiar=row["Disminucion Habilidad Estudiar"],
            disminucion_habilidad_trabajar=row["Disminucion Habilidad Trabajar"],
            disminucion_actividad_domestica=row["Disminucion Actividades Domesticas"],
            necesita_cuidador=row["Necesita Cuidador"],
            responsable_cuidado=row["Responsable Cuidado"],
            dificultad_traslado=row["Dificultad Traslado"],
            residencia=row["Residencia"],
            periodo_espera=periodo,  # vinculación
        )
        

        # Persistir todo en la base
        self.db.add(
            paciente
        )  # por cascada se guarda paciente, periodo, info_medica y psicosocial
        self.db.commit()
        self.db.refresh(paciente)

        print(f"Paciente {paciente.nombre} guardado con id {paciente.id}")

    def verificar_paciente(self, rut: str) -> bool:
        return self.db.query(Paciente).filter(Paciente.rut == rut).first() is not None

    def cargar_datos(self, contents: bytes):
        excel_data = BytesIO(contents)

        # Leer la primera hoja en pandas
        excel_data.seek(0)
        df = pd.read_excel(excel_data, engine="openpyxl")

        for row in df.to_dict(orient="records"):
            rut_completo = str(row["Rut"]) + "-" + str(row["DV"])
            if not self.verificar_paciente(rut_completo):
                self.cargar_paciente(row)
        pass
