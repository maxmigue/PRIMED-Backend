# File: app\services\CalculadoraPuntaje.py
# Created: 2025-07-24


from sqlalchemy import desc, asc, func, or_, cast, Date
from datetime import date
from sqlalchemy.orm import Session
from app.models import (
    PeriodoEspera,
    Diagnostico,
    DetalleDiagnostico,
    DetallePacientePatologia,
    InformacionMedica,
    InformacionPsicosocial,
    Paciente,
)
from app.const.const import (
    comorbilityConstant,
    diagnosticConstant,
    INDICATOR_RANGE,
    CVW,
    PVW,
    VARS
)
import math

class CalculadoraPuntaje:
    """
    Clase para calcular el puntaje dinámico de priorización de pacientes
    basada en criterios clínicos y psicosociales, considerando diagnósticos,
    comorbilidades y urgencias, utilizando información médica y psicosocial
    almacenada en la base de datos.
    """

    def __init__(self, db: Session) -> None:
        """
        Inicializa el ScoreCalculator con una sesión de base de datos.
        :param db: Sesión SQLAlchemy.
        """
        self.db = db

    @staticmethod
    def vulneability(fecha_ingreso: date, fecha_calculo: date, plazo_maximo_cirugia: date, urgencia_relativa: int) -> float:
        """
        Calcula el factor de vulnerabilidad del paciente.
        :param fecha_ingreso: Fecha de ingreso del paciente a la lista.
        :param fecha_calculo: Fecha en la que se calcula el puntaje.
        :param plazo_maximo_cirugia: Plazo máximo recomendado para cirugía.
        :param urgencia_relativa: Grado de urgencia relativa (entero).
        :return: Valor de vulnerabilidad.
        """
        URG_MAX = 10
        v = (fecha_calculo - fecha_ingreso).days / (plazo_maximo_cirugia - fecha_ingreso).days
        if fecha_calculo < plazo_maximo_cirugia:
            return v * math.log10(1 + urgencia_relativa) / math.log10(1 + URG_MAX) + 1
        return v * math.exp(urgencia_relativa / URG_MAX)

    @staticmethod
    def riesgo_diagnostico(diagnostics: list[Diagnostico]) -> float:
        """
        Calcula el riesgo agregado de los diagnósticos activos.
        :param diagnostics: Lista de diagnósticos.
        :return: Riesgo ajustado por el número y peso de los diagnósticos.
        """
        w_d = sum(d.peso for d in diagnostics)
        return w_d * diagnosticConstant(len(diagnostics))

    def peso_dinamico(self, curret_date: date, addmission_date: date, indicator: str) -> float:
        """
        Calcula el peso dinámico en función de los días de espera y el tipo de indicador.
        :param curret_date: Fecha de cálculo.
        :param addmission_date: Fecha de ingreso del paciente.
        :param indicator: Tipo de indicador.
        :return: Peso dinámico.
        """
        days = (curret_date - addmission_date).days / 180
        # Usar min/max para evitar index out of range
        idx = min(int(days), 5)
        return INDICATOR_RANGE[indicator][idx] * days

    def _score_dinamico(self, items: dict, curret_date: date, addmission_date: date) -> float:
        """
        Calcula el puntaje dinámico genérico para un conjunto de variables.
        :param items: Diccionario {nombre_indicador: valor}.
        :return: Puntaje acumulado.
        """
        return sum(
            value * self.peso_dinamico(curret_date, addmission_date, key)
            for key, value in items.items()
        )

    def score_dinamico_clinico(self, im: InformacionMedica, curret_date: date, addmission_date: date) -> float:
        """
        Calcula el puntaje clínico dinámico a partir de la información médica.
        """
        t_max_espera = (im.plazo_maximo_cirugia - addmission_date).days
        t_lista_espera = (curret_date - addmission_date).days
        items = {
            "sever": im.progresion_severidad,
            "urg": im.urgencia_relativa,
            "jclin": t_max_espera,
            "tsuen": im.trastorno_sueno,
            "pis": im.mejora_cirugia,
            "com": im.desarrollo_comorbilidades,
            "hanor": im.hallazgos_anormales,
            "olim": im.otras_limitaciones,
            "psca": im.dolor_eva,
            "tlist": t_lista_espera,
        }
        return self._score_dinamico(items, curret_date, addmission_date)

    def score_dinamico_psicosocial(self, ip: InformacionPsicosocial, curret_date: date, addmission_date: date) -> float:
        """
        Calcula el puntaje psicosocial dinámico a partir de la información psicosocial.
        """
        items = {
            "dest": ip.disminucion_habilidad_estudiar,
            "dtrab": ip.disminucion_habilidad_trabajar,
            "lfam": ip.disminucion_actividad_domestica,
            "ncuid": ip.necesita_cuidador,
            "rcuid": ip.responsable_cuidado,
            "dtras": ip.dificultad_traslado,
            "acc": ip.residencia,
        }
        return self._score_dinamico(items, curret_date, addmission_date)

    def dynamic_score(self, periodo_id: int, fecha_calculo: date) -> float | None:
        """
        Calcula el puntaje dinámico total de priorización para un periodo y fecha dados.
        :param periodo_id: ID del periodo de espera.
        :param fecha_calculo: Fecha en la que se calcula el puntaje.
        :return: Puntaje final o None si falta información.
        """
        m_info = (
            self.db.query(InformacionMedica)
            .filter(
                InformacionMedica.periodo_espera_id == periodo_id,
            )
            .order_by(desc(InformacionMedica.fecha_creacion))
            .first()
        )
        if m_info is None:
            return None

        p_info = (
            self.db.query(InformacionPsicosocial)
            .filter(
                InformacionPsicosocial.periodo_espera_id == periodo_id,
            )
            .order_by(desc(InformacionPsicosocial.fecha_creacion))
            .first()
        )
        if p_info is None:
            return None

        p = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if p is None:
            return None

        priorization = self.vulneability(
            p.fecha_inicio_espera.date(),
            fecha_calculo,
            m_info.plazo_maximo_cirugia,
            m_info.urgencia_relativa,
        )

        detalle_diagnosticos = (
            self.db.query(DetalleDiagnostico)
            .filter(
                DetalleDiagnostico.periodo_espera_id == periodo_id,
            )
            .order_by(desc(DetalleDiagnostico.fecha_creacion))
            .all()
        )
        diagnosticos = [d.diagnostico for d in detalle_diagnosticos]
        if not diagnosticos:
            return None

        comorbilidades = (
            self.db.query(DetallePacientePatologia)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo_id)
            .count()
        )

        addm_date = p.fecha_inicio_espera.date()
        p_din_clin = self.score_dinamico_clinico(m_info, fecha_calculo, addm_date)
        p_din_psico = self.score_dinamico_psicosocial(p_info, fecha_calculo, addm_date)

        dynamic_score = (
            p_din_clin
            + p_din_psico
            + self.riesgo_diagnostico(diagnosticos)
            * self.peso_dinamico(fecha_calculo, addm_date, "diag")
            + comorbilityConstant(comorbilidades)
            * self.peso_dinamico(fecha_calculo, addm_date, "com")
        ) * priorization
        
        return dynamic_score
    
    
    """"""
    
    @staticmethod
    def riesgo_edad(e_min: int, e_max: int, e_p: int) -> float:
        return 1 + (e_p - e_min) / (e_max - e_min)
    
    
    def rango_edad(self, fecha_calculo: date):
        # Arma la base del query una sola vez
        query = (
            self.db.query(Paciente.edad)
            .join(Paciente.periodo_espera)
            .filter(
                PeriodoEspera.active == True,
                or_(
                    PeriodoEspera.fecha_fin_espera > fecha_calculo,
                    PeriodoEspera.fecha_fin_espera == None
                )
            )
        )

        # Obtén mínimo y máximo en una sola consulta, si quieres máxima eficiencia
        edades = query.with_entities(
            func.min(Paciente.edad).label("edad_min"),
            func.max(Paciente.edad).label("edad_max")
        ).first()

        # edades será una tupla: (edad_min, edad_max)
        return edades.edad_min, edades.edad_max
    
    
    def puntaje_medico(self, periodo_id: int, fecha_inicio: date = None) -> float | None:
        medical_info = self.db.query(InformacionMedica).filter(InformacionMedica.periodo_espera_id == periodo_id).order_by(desc(InformacionMedica.fecha_creacion)).first()
        if medical_info is None:
            return
        
        t_maximo_espera = (
            medical_info.plazo_maximo_cirugia - fecha_inicio
        ).days

        return (
            medical_info.progresion_severidad * CVW["sever"] / VARS
            + medical_info.urgencia_relativa * CVW["urg"] / VARS
            + t_maximo_espera * CVW["jclin"] / VARS
            + medical_info.trastorno_sueno * CVW["tsuen"] / VARS
            + medical_info.mejora_cirugia * CVW["pis"] / VARS
            + medical_info.desarrollo_comorbilidades * CVW["com"] / VARS
            + medical_info.hallazgos_anormales * CVW["hanor"] / VARS
            + medical_info.otras_limitaciones * CVW["olim"] / VARS
            + medical_info.dolor_eva * CVW["psca"] / VARS
            + medical_info.cama_cuidado_critico * CVW["crit"] / VARS
        )
    
    
    def puntaje_psicosocial(self, periodo_id: int) -> float | None:
        psicosocial_info = self.db.query(InformacionPsicosocial).filter(InformacionPsicosocial.periodo_espera_id == periodo_id).order_by(desc(InformacionPsicosocial.fecha_creacion)).first()
        if psicosocial_info is None:
            return
        
        return (
            psicosocial_info.disminucion_habilidad_estudiar * PVW["dest"] / VARS
            + psicosocial_info.disminucion_habilidad_trabajar * PVW["dtrab"] / VARS
            + psicosocial_info.disminucion_actividad_domestica * PVW["lfam"] / VARS
            + psicosocial_info.necesita_cuidador * PVW["ncuid"] / VARS
            + psicosocial_info.responsable_cuidado * PVW["rcuid"] / VARS
            + psicosocial_info.dificultad_traslado * PVW["dtras"] / VARS
            + psicosocial_info.residencia * PVW["acc"] / VARS
        )
    
    
    def static_score(self, periodo_id: int) -> float:

        periodo: PeriodoEspera = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.id == periodo_id)
            .first()
        )

        e_min, e_max = self.rango_edad(date.today())

        paciente: Paciente = periodo.paciente

        x = self.riesgo_edad(e_min, e_max, paciente.edad)

        detalle_diagnosticos = (
            self.db.query(DetalleDiagnostico)
            .filter(
                DetalleDiagnostico.periodo_espera_id == periodo_id,
            )
            .order_by(desc(DetalleDiagnostico.fecha_creacion))
            .all()
        )

        diagnosticos = [d.diagnostico for d in detalle_diagnosticos]
        if not diagnosticos:
            return None

        conteo_patologias = (
            self.db.query(DetallePacientePatologia)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo_id)
            .count()
        )

        y = comorbilityConstant(conteo_patologias) + self.riesgo_diagnostico(diagnosticos)

        puntaje_medico = self.puntaje_medico(periodo_id, periodo.fecha_inicio_espera.date())
        puntaje_psicosocial = self.puntaje_psicosocial(periodo_id)

        return puntaje_medico + puntaje_psicosocial + x + y
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    