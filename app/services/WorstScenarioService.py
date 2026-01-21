from datetime import date
import calendar
import pandas as pd
from sqlalchemy.orm import Session
from dateutil.relativedelta import relativedelta

from app.services.PredictorAI import PredictorAI
from app.services.CalculadoraPuntaje import CalculadoraPuntaje
from app.models import PeriodoEspera, InformacionMedica


class WorstScenarioService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def simular_peor_escenario(
        self,
        periodo_id: int,
        months: int = 12,
    ):
        # 🔹 Inicializar CalculadoraPuntaje
        calculadora = CalculadoraPuntaje(self.db)

        # 🔹 Obtener periodo y fecha de inicio
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if not periodo:
            return None
            
        fecha_inicio_espera = periodo.fecha_inicio_espera.date()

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

        # ⚡ Configuración de peor escenario
        SHOCK_MONTH = 1  # Mes a partir del cual ocurre el empeoramiento

        # 🔥 Valores máximos para simular el peor escenario
        MAX_VALUES = {
            "urgencia_relativa": 10,
            "hallazgos_anormales": 2,
            "cama_cuidado_critico": True,  # Boolean field, must be True/False
            "progresion_severidad": 10,
            "desarrollo_comorbilidades": 10,
            "trastorno_sueno": 10,
            "mejora_cirugia": 10,
            "otras_limitaciones": 10,
            "dolor_eva": 10
        }

        # 🔹 Calcular puntajes dinámicos mes a mes
        priorities = []
        simulated_total_scores = []
        
        for month in range(0, months + 1):
            # Calcular fecha para este mes
            current_date = date.today() + relativedelta(months=month)
            
            # 🔥 PEOR ESCENARIO: Modificar temporalmente la información médica
            if month >= SHOCK_MONTH:
                # Obtener información médica actual
                m_info = self.db.query(InformacionMedica).filter(
                    InformacionMedica.periodo_espera_id == periodo_id
                ).order_by(InformacionMedica.fecha_creacion.desc()).first()
                
                if m_info:
                    # Guardar valores originales
                    original_values = {
                        "urgencia_relativa": m_info.urgencia_relativa,
                        "hallazgos_anormales": m_info.hallazgos_anormales,
                        "cama_cuidado_critico": m_info.cama_cuidado_critico,
                        "progresion_severidad": m_info.progresion_severidad,
                        "desarrollo_comorbilidades": m_info.desarrollo_comorbilidades,
                        "trastorno_sueno": m_info.trastorno_sueno,
                        "mejora_cirugia": m_info.mejora_cirugia,
                        "otras_limitaciones": m_info.otras_limitaciones,
                        "dolor_eva": m_info.dolor_eva
                    }
                    
                    # Aplicar valores del peor escenario
                    for key, max_val in MAX_VALUES.items():
                        setattr(m_info, key, max_val)
                    
                    self.db.flush()  # Aplicar cambios temporalmente
                    
                    # Calcular puntaje dinámico con valores del peor escenario
                    dinamico = calculadora.dynamic_score(periodo_id, current_date)
                    
                    # Restaurar valores originales
                    for key, original_val in original_values.items():
                        setattr(m_info, key, original_val)
                    
                    self.db.flush()  # Restaurar cambios
                else:
                    dinamico = calculadora.dynamic_score(periodo_id, current_date)
            else:
                # Antes del shock: cálculo normal
                dinamico = calculadora.dynamic_score(periodo_id, current_date)
            
            if dinamico is None:
                return None
            
            # Obtener puntaje estático (ingreso_score)
            estatico = periodo.ingreso_score or 0.0
            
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
