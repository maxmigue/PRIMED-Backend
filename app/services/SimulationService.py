from datetime import date
import pandas as pd
import numpy as np
import calendar
from sqlalchemy.orm import Session

from app.services.PredictorAI import PredictorAI

class SimulationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def simular_evolucion(
        self,
        periodo_id: int,
        months=12,
        variable_weights=None,
        all_features=None,
        base_growth=0.1,
        competitive_factor=0.2
    ):
        predictor = PredictorAI(self.db)
        model = predictor.load_model('modelo-ai/optimized_lgbm_model.txt')
        initial_state = predictor.get_predictors(periodo_id, date.today())

        # Orden de las features
        all_features = [
            "Sever", "Urg", "Jclin", "Tsuen", "Tlist", "Pmcx", "Dest", "Com", "Lfam",
            "Hanor", "Opat", "Diag", "Olim", "Ncuid", "Rcuid", "Dolor", "Dtrab",
            "Acc", "Dtras", "Ccrit"
        ]

        # Convertir a pandas.Series (único paciente)
        initial_state = pd.Series(initial_state[0], index=all_features)

        # Variables que cambian con el tiempo (dinámicas)
        dynamic_vars = ["Sever", "Urg", "Tsuen", "Dest", "Com", "Lfam", "Hanor", "Olim", "Dolor"]

        # Pesos por defecto
        if variable_weights is None:
            variable_weights = {var: base_growth for var in dynamic_vars}

        # Guardar el estado inicial (Mes 0)
        states = [initial_state]

        # Fecha base
        base_year = date.today().year
        base_month = date.today().month

        # Simular mes a mes
        for month in range(1, months + 1):
            next_state = states[-1].copy()

            # 1️⃣ Actualizar solo las variables dinámicas
            for var in dynamic_vars:
                growth_rate = variable_weights.get(var, base_growth)
                relative_growth = competitive_factor * (1 / (1 + np.mean(states[-1][dynamic_vars])))
                next_state[var] *= (1 + growth_rate + relative_growth)

            # 2️⃣ Actualizar Tlist con los días acumulados
            next_state["Tlist"] = states[0]["Tlist"] + sum(
                calendar.monthrange(
                    base_year + (base_month + i - 1) // 12,
                    (base_month + i - 1) % 12 + 1
                )[1]
                for i in range(1, month + 1)
            )

            states.append(next_state.clip(lower=0))

        # Crear DataFrame con todos los meses (incluye Mes 0)
        month_labels = [f"Mes {i}" for i in range(0, months + 1)]
        states_df = pd.DataFrame(states, columns=initial_state.index, index=month_labels)

        # Predecir prioridades mes a mes
        priorities = model.predict(states_df[all_features])

        # Crear salida estructurada
        result = {
            "Prioridad": {f"Mes {i}": float(priorities[i]) for i in range(months + 1)},
            "Simulacion": states_df.to_dict(orient="index")
        }

        return result
