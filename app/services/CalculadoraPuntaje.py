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
    VARS,
    NORMALIZATION_MIN,
    NORMALIZATION_MAX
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

    @staticmethod
    def normalize_value(value: float, var_name: str) -> float:
        """
        Normaliza un valor usando Min-Max scaling [0, 1].
        :param value: Valor a normalizar.
        :param var_name: Nombre de la variable (debe estar en NORMALIZATION_MIN/MAX).
        :return: Valor normalizado entre 0 y 1.
        """
        # Mapeo de nombres de variables a nombres en NORMALIZATION_MIN/MAX
        var_mapping = {
            "sever": "Sever",
            "urg": "Urg",
            "jclin": "JClin",
            "tsuen": "Tsuen",
            "tlist": "Tlist",
            "pis": "Pis",
            "dest": "Dest",
            "com": "Com",
            "lfam": "Lfam",
            "hanor": "Hanor",
            "opat": "Opat",
            "diag": "Diag",
            "olim": "Olim",
            "ncuid": "Ncuid",
            "rcuid": "Rcuid",
            "psca": "Dolor",
            "dtrab": "Dtrab",
            "acc": "Acc",
            "dtras": "Dtras",
            "crit": "Ccrit"
        }
        
        norm_var = var_mapping.get(var_name)
        if norm_var is None:
            # Si no está en el mapeo, devolver el valor original (sin normalizar)
            return value
        
        min_val = NORMALIZATION_MIN.get(norm_var, 0)
        max_val = NORMALIZATION_MAX.get(norm_var, 1)
        
        # Evitar división por cero
        if max_val == min_val:
            return 0.0
        
        # Normalizar entre [0, 1]
        normalized = (value - min_val) / (max_val - min_val)
        
        # Asegurar que esté dentro del rango [0, 1]
        return max(0.0, min(1.0, normalized))

    def _score_dinamico(self, items: dict, curret_date: date, addmission_date: date) -> float:
        """
        Calcula el puntaje dinámico genérico para un conjunto de variables.
        :param items: Diccionario {nombre_indicador: valor}.
        :return: Puntaje acumulado.
        """
        total = 0
        for key, value in items.items():
            # Normalizar el valor antes de calcular el score
            normalized_value = self.normalize_value(value, key)
            peso = self.peso_dinamico(curret_date, addmission_date, key)
            #print(f"{key}: valor={value}, normalizado={normalized_value:.4f}, peso_dinamico={peso:.4f}")
            total += normalized_value * peso
        return total

    def score_dinamico_clinico(self, im: InformacionMedica, curret_date: date, addmission_date: date) -> float:
        """
        Calcula el puntaje clínico dinámico a partir de la información médica.
        Los valores se normalizan usando Min-Max scaling antes de aplicar los pesos.
        """
        t_max_espera = (im.plazo_maximo_cirugia - addmission_date).days
        t_lista_espera = (curret_date - addmission_date).days
        
        # Los valores se normalizarán automáticamente en _score_dinamico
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
        Los valores se normalizan usando Min-Max scaling antes de aplicar los pesos.
        """
        # Los valores se normalizarán automáticamente en _score_dinamico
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

        #print(self.riesgo_diagnostico(diagnosticos))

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
            return None
        
        # Validar campos obligatorios
        if medical_info.plazo_maximo_cirugia is None:
            return None
        
        t_maximo_espera = (
            medical_info.plazo_maximo_cirugia - fecha_inicio
        ).days

        return (
            (medical_info.progresion_severidad or 0) * CVW["sever"] / VARS
            + (medical_info.urgencia_relativa or 0) * CVW["urg"] / VARS
            + t_maximo_espera * CVW["jclin"] / VARS
            + (medical_info.trastorno_sueno or 0) * CVW["tsuen"] / VARS
            + (medical_info.mejora_cirugia or 0) * CVW["pis"] / VARS
            + (medical_info.desarrollo_comorbilidades or 0) * CVW["com"] / VARS
            + (medical_info.hallazgos_anormales or 0) * CVW["hanor"] / VARS
            + (medical_info.otras_limitaciones or 0) * CVW["olim"] / VARS
            + (medical_info.dolor_eva or 0) * CVW["psca"] / VARS
            + (1 if medical_info.cama_cuidado_critico else 0) * CVW["crit"] / VARS
        )
    
    
    def puntaje_psicosocial(self, periodo_id: int) -> float | None:
        psicosocial_info = self.db.query(InformacionPsicosocial).filter(InformacionPsicosocial.periodo_espera_id == periodo_id).order_by(desc(InformacionPsicosocial.fecha_creacion)).first()
        if psicosocial_info is None:
            return None
        
        return (
            (psicosocial_info.disminucion_habilidad_estudiar or 0) * PVW["dest"] / VARS
            + (psicosocial_info.disminucion_habilidad_trabajar or 0) * PVW["dtrab"] / VARS
            + (psicosocial_info.disminucion_actividad_domestica or 0) * PVW["lfam"] / VARS
            + (psicosocial_info.necesita_cuidador or 0) * PVW["ncuid"] / VARS
            + (psicosocial_info.responsable_cuidado or 0) * PVW["rcuid"] / VARS
            + (psicosocial_info.dificultad_traslado or 0) * PVW["dtras"] / VARS
            + (psicosocial_info.residencia or 0) * PVW["acc"] / VARS
        )
    
    
    def static_score(self, periodo_id: int) -> float | None:

        periodo: PeriodoEspera = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.id == periodo_id)
            .first()
        )
        
        if not periodo:
            return None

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
        
        # Validar que ambos puntajes se hayan calculado correctamente
        if puntaje_medico is None or puntaje_psicosocial is None:
            return None

        return puntaje_medico + puntaje_psicosocial + x + y
