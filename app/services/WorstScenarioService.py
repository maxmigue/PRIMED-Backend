from datetime import date
import calendar
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc
from dateutil.relativedelta import relativedelta
from copy import deepcopy

from app.services.PredictorAI import PredictorAI
from app.services.CalculadoraPuntaje import CalculadoraPuntaje
from app.models import PeriodoEspera, InformacionMedica, InformacionPsicosocial, DetalleDiagnostico, DetallePacientePatologia
from app.const.const import comorbilityConstant


class WorstScenarioService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _obtener_datos_periodo_peor_escenario(self, periodo_id: int):
        """
        Obtiene todos los datos necesarios del periodo en una sola operación.
        Similar a SimulationService pero incluye la lógica de peor escenario.
        """
        # Obtener periodo
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if not periodo:
            return None
        
        # Obtener información médica
        m_info = (
            self.db.query(InformacionMedica)
            .filter(InformacionMedica.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionMedica.fecha_creacion))
            .first()
        )
        if not m_info:
            return None
        
        # Obtener información psicosocial
        p_info = (
            self.db.query(InformacionPsicosocial)
            .filter(InformacionPsicosocial.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionPsicosocial.fecha_creacion))
            .first()
        )
        if not p_info:
            return None
        
        # Obtener diagnósticos
        detalle_diagnosticos = (
            self.db.query(DetalleDiagnostico)
            .filter(DetalleDiagnostico.periodo_espera_id == periodo_id)
            .order_by(desc(DetalleDiagnostico.fecha_creacion))
            .all()
        )
        diagnosticos = [d.diagnostico for d in detalle_diagnosticos]
        if not diagnosticos:
            return None
        
        # Contar comorbilidades
        comorbilidades = (
            self.db.query(DetallePacientePatologia)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo_id)
            .count()
        )
        
        # Guardar valores originales de la información médica
        valores_originales = {
            "urgencia_relativa": m_info.urgencia_relativa,
            "hallazgos_anormales": m_info.hallazgos_anormales,
            "cama_cuidado_critico": m_info.cama_cuidado_critico,
            "progresion_severidad": m_info.progresion_severidad,
            "desarrollo_comorbilidades": m_info.desarrollo_comorbilidades,
            "trastorno_sueno": m_info.trastorno_sueno,
            "mejora_cirugia": m_info.mejora_cirugia,
            "otras_limitaciones": m_info.otras_limitaciones,
            "dolor_eva": m_info.dolor_eva,
            "plazo_maximo_cirugia": m_info.plazo_maximo_cirugia
        }
        
        return {
            "periodo": periodo,
            "info_medica": m_info,
            "info_psicosocial": p_info,
            "diagnosticos": diagnosticos,
            "num_comorbilidades": comorbilidades,
            "fecha_inicio": periodo.fecha_inicio_espera.date(),
            "ingreso_score": periodo.ingreso_score or 0.0,
            "valores_originales": valores_originales
        }

    def _calcular_puntaje_peor_escenario_optimizado(
        self, 
        datos_periodo: dict, 
        fecha_calculo: date, 
        calculadora: CalculadoraPuntaje,
        aplicar_peor_escenario: bool = False
    ) -> float:
        """
        Calcula el puntaje dinámico en el peor escenario usando datos pre-cargados.
        No realiza consultas a la BD, modifica los datos en memoria.
        """
        m_info = datos_periodo["info_medica"]
        p_info = datos_periodo["info_psicosocial"]
        fecha_inicio = datos_periodo["fecha_inicio"]
        diagnosticos = datos_periodo["diagnosticos"]
        comorbilidades = datos_periodo["num_comorbilidades"]
        
        # Si es peor escenario, aplicar valores máximos temporalmente
        if aplicar_peor_escenario:
            MAX_VALUES = {
                "urgencia_relativa": 10,
                "hallazgos_anormales": 2,
                "cama_cuidado_critico": True,
                "progresion_severidad": 10,
                "desarrollo_comorbilidades": 10,
                "trastorno_sueno": 10,
                "mejora_cirugia": 10,
                "otras_limitaciones": 10,
                "dolor_eva": 10
            }
            
            # Aplicar valores del peor escenario en memoria (sin afectar BD)
            for key, max_val in MAX_VALUES.items():
                setattr(m_info, key, max_val)
        
        # Calcular vulnerabilidad
        priorization = calculadora.vulneability(
            fecha_inicio,
            fecha_calculo,
            m_info.plazo_maximo_cirugia,
            m_info.urgencia_relativa,
        )
        
        # Calcular puntajes dinámicos
        p_din_clin = calculadora.score_dinamico_clinico(m_info, fecha_calculo, fecha_inicio)
        p_din_psico = calculadora.score_dinamico_psicosocial(p_info, fecha_calculo, fecha_inicio)
        
        # Calcular puntaje dinámico total
        dynamic_score = (
            p_din_clin
            + p_din_psico
            + calculadora.riesgo_diagnostico(diagnosticos)
            * calculadora.peso_dinamico(fecha_calculo, fecha_inicio, "diag")
            + comorbilityConstant(comorbilidades)
            * calculadora.peso_dinamico(fecha_calculo, fecha_inicio, "com")
        ) * priorization
        
        # Si aplicamos peor escenario, restaurar valores originales
        if aplicar_peor_escenario:
            for key, original_val in datos_periodo["valores_originales"].items():
                if key != "plazo_maximo_cirugia":  # Este nunca cambia
                    setattr(m_info, key, original_val)
        
        return dynamic_score

    def simular_peor_escenario(
        self,
        periodo_id: int,
        months: int = 12,
    ):
        # 🔹 Inicializar CalculadoraPuntaje
        calculadora = CalculadoraPuntaje(self.db)

        # 🔹 Obtener todos los datos del periodo UNA SOLA VEZ
        datos_periodo = self._obtener_datos_periodo_peor_escenario(periodo_id)
        if not datos_periodo:
            return None

        # 🔹 Generar etiquetas de meses reales
        month_labels = []
        base_date = date.today()
        
        # Diccionario de nombres de meses en español
        meses_espanol = {
            1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr",
            5: "May", 6: "Jun", 7: "Jul", 8: "Ago",
            9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"
        }
        
        for i in range(0, months + 1):
            fecha_mes = base_date + relativedelta(months=i)
            mes_nombre = meses_espanol[fecha_mes.month]
            anio_corto = str(fecha_mes.year)[-2:]  # Últimos 2 dígitos del año
            month_labels.append(f"{mes_nombre}-{anio_corto}")

        # Configuración de peor escenario
        SHOCK_MONTH = 1  # Mes a partir del cual ocurre el empeoramiento

        # 🔹 Calcular puntajes dinámicos mes a mes usando datos en memoria
        priorities = []
        simulated_total_scores = []
        
        for month in range(0, months + 1):
            # Calcular fecha para este mes
            current_date = date.today() + relativedelta(months=month)
            
            # Determinar si aplicar peor escenario
            aplicar_peor = (month >= SHOCK_MONTH)
            
            # Calcular puntaje dinámico usando la función optimizada (sin consultas a BD)
            dinamico = self._calcular_puntaje_peor_escenario_optimizado(
                datos_periodo, 
                current_date, 
                calculadora,
                aplicar_peor_escenario=aplicar_peor
            )
            
            # Obtener puntaje estático
            estatico = datos_periodo["ingreso_score"]
            
            # Puntaje total
            total_score = dinamico + estatico
            
            priorities.append(dinamico)
            simulated_total_scores.append(total_score)

        # 🔹 Obtener referencias de otros puestos en la lista
        # Puesto 10
        puesto_10 = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.posicion_lista == 10, 
            PeriodoEspera.active == True
        ).first()
        
        score_puesto_10 = None
        if puesto_10:
            dyn_10 = calculadora.dynamic_score(puesto_10.id, date.today())
            if dyn_10 is not None:
                score_puesto_10 = dyn_10 + (puesto_10.ingreso_score or 0.0)

        # Puesto 5
        puesto_5 = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.posicion_lista == 5, 
            PeriodoEspera.active == True
        ).first()
        
        score_puesto_5 = None
        if puesto_5:
            dyn_5 = calculadora.dynamic_score(puesto_5.id, date.today())
            if dyn_5 is not None:
                score_puesto_5 = dyn_5 + (puesto_5.ingreso_score or 0.0)

        # Puesto 1
        puesto_1 = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.posicion_lista == 1, 
            PeriodoEspera.active == True
        ).first()
        
        score_puesto_1 = None
        if puesto_1:
            dyn_1 = calculadora.dynamic_score(puesto_1.id, date.today())
            if dyn_1 is not None:
                score_puesto_1 = dyn_1 + (puesto_1.ingreso_score or 0.0)

        # 🔹 Calcular estadísticas
        # A) Mes Crítico (Mayor aumento)
        max_increase = -float('inf')
        critical_month = month_labels[0]
        
        for i in range(1, len(simulated_total_scores)):
            diff = simulated_total_scores[i] - simulated_total_scores[i-1]
            if diff > max_increase:
                max_increase = diff
                critical_month = month_labels[i]

        # B) Mes Supera Puesto 10
        overtake_month_10 = "No alcanza"
        if score_puesto_10 is not None:
            for i, score in enumerate(simulated_total_scores):
                if score > score_puesto_10:
                    overtake_month_10 = month_labels[i]
                    break
        else:
            overtake_month_10 = "N/A"

        # B.1) Mes Supera Puesto 5
        overtake_month_5 = "No alcanza"
        if score_puesto_5 is not None:
            for i, score in enumerate(simulated_total_scores):
                if score > score_puesto_5:
                    overtake_month_5 = month_labels[i]
                    break
        else:
            overtake_month_5 = "N/A"

        # B.2) Mes Supera Puesto 1
        overtake_month_1 = "No alcanza"
        if score_puesto_1 is not None:
            for i, score in enumerate(simulated_total_scores):
                if score > score_puesto_1:
                    overtake_month_1 = month_labels[i]
                    break
        else:
            overtake_month_1 = "N/A"

        # C) Otras estadísticas
        max_priority = max(simulated_total_scores)
        total_increase = simulated_total_scores[-1] - simulated_total_scores[0]
        avg_increase = total_increase / months if months > 0 else 0.0

        # 🔹 Resultado estructurado
        result = {
            "Prioridad": {month_labels[i]: float(priorities[i]) for i in range(months + 1)},
            "Simulacion": {month_labels[i]: float(simulated_total_scores[i]) for i in range(months + 1)},
            "Estadisticas": {
                "MesCritico": critical_month,
                "MesSuperaPuesto10": overtake_month_10,
                "MesSuperaPuesto5": overtake_month_5,
                "MesSuperaPuesto1": overtake_month_1,
                "PrioridadMaxima": float(max_priority),
                "AumentoTotal": float(total_increase),
                "PromedioAumentoMensual": float(avg_increase),
                "ReferenciaPuesto10": float(score_puesto_10) if score_puesto_10 else None,
                "ReferenciaPuesto5": float(score_puesto_5) if score_puesto_5 else None,
                "ReferenciaPuesto1": float(score_puesto_1) if score_puesto_1 else None
            }
        }

        # ============================================================
        # 🔹 CÓDIGO COMENTADO: Simulación de peor escenario usando Modelo ML
        # ============================================================
        # predictor = PredictorAI(self.db)
        # model = predictor.load_model("modelo-ai/optimized_lgbm_model.txt")
        # initial_state = predictor.get_predictors(periodo_id, date.today())
        #
        # # Features del modelo
        # all_features = ["Tlist", "Jclin", "Urg", "Hanor", "Ccrit"]
        #
        # # Convertir a pandas.Series
        # initial_state = pd.Series(initial_state[0], index=all_features)
        #
        # # Variables
        # dynamic_vars = ["Urg", "Hanor", "Ccrit"]
        # time_vars = ["Tlist"]
        # constant_vars = ["Jclin"]
        #
        # # Configuración de peor escenario para ML
        # MAX_CATEGORY = {
        #     "Hanor": 2.0,
        #     "Urg": 10.0,
        #     "Ccrit": 2.0,
        # }
        # SHOCK_MONTH = 1
        # TLIST_WORST_FACTOR = 1.3
        #
        # states = [initial_state]
        # current_date = date.today()
        #
        # for month in range(1, months + 1):
        #     next_state = states[-1].copy()
        #     current_date = date.today() + relativedelta(months=month)
        #
        #     days_in_month = calendar.monthrange(
        #         current_date.year,
        #         current_date.month
        #     )[1]
        #     tlist_normal = states[-1]["Tlist"] + days_in_month
        #
        #     next_state["Jclin"] = states[0]["Jclin"]
        #
        #     for var in dynamic_vars + time_vars:
        #         indicator = var.lower()
        #         if indicator == "ccrit":
        #             indicator = "crit"
        #
        #         peso_real = calculadora.peso_dinamico(
        #             current_date,
        #             fecha_inicio_espera,
        #             indicator
        #         )
        #
        #         if var == "Tlist":
        #             valor_normal = states[0][var] * peso_real
        #         else:
        #             valor_normal = states[0][var] * peso_real
        #
        #         if month >= SHOCK_MONTH and var in dynamic_vars:
        #             base_shock = MAX_CATEGORY[var]
        #             valor_peor = base_shock * peso_real
        #         elif month >= SHOCK_MONTH and var == "Tlist":
        #             valor_peor = valor_normal * TLIST_WORST_FACTOR
        #         else:
        #             valor_peor = valor_normal
        #
        #         next_state[var] = max(0.0, valor_peor)
        #
        #     states.append(next_state)
        #
        # states_df = pd.DataFrame(states, columns=initial_state.index, index=month_labels)
        # priorities_ml = model.predict(states_df[all_features])
        # ============================================================

        return result
