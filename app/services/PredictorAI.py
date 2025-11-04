from datetime import date, datetime
import os
from sqlalchemy import desc
from sqlalchemy.orm import Session
from app.const.const import NORMALIZATION_MEAN, NORMALIZATION_STD, comorbilityConstant
from app.models import (
    PeriodoEspera,
    Diagnostico,
    DetalleDiagnostico,
    DetallePacientePatologia,
    InformacionMedica,
    InformacionPsicosocial,
    Paciente,
)
from app.services.CalculadoraPuntaje import CalculadoraPuntaje
import pickle
import numpy as np
import lightgbm as lgb
import joblib
import pandas as pd

# Variables utilizadas en el modelo (Necesitan normalizarse)
vars = [
    "Sever",        
    "Urg",          
    "JClin",        
    "Tsuen",        
    "Tlist",        
    "Pis",          
    "Dest",         
    "Com",          
    "Lfam",         
    "Hanor",        
    "Opat",        
    "Diag",         
    "Olim",         
    "Ncuid",        
    "Rcuid",        
    "Dolor",        
    "Dtrab",        
    "Acc",         
    "Dtras",        
    "Ccrit"        
]

class PredictorAI:
    def __init__(self, db: Session) -> None:
        """
        Inicializa el Predictor AI con una sesión de base de datos.
        :param db: Sesión SQLAlchemy.
        """
        self.db = db

    def predict(self, periodo_id: int, date: date, model: lgb.Booster):
        """
        Realiza una predicción basada en el periodo de espera y la fecha proporcionada.
        :param periodo_id: ID del periodo de espera.
        :param date: Fecha para la predicción.
        :param model: Modelo de IA cargado.
        :return: Lista de variables para la predicción o None si no se puede realizar.
        """
        X = self.get_predictors(periodo_id, date)

        # Utilizar modelo de IA para predecir el puntaje
        score = model.predict(X)

        # Convertir a float o lista nativa antes de devolver
        if isinstance(score, np.ndarray):
            score = score.tolist()

        #print(score)

        return float(score[0]) if len(score) == 1 else score
    
    def explain(self, periodo_id: int, explainer) -> dict:
        """
        Genera explicaciones SHAP para la predicción del periodo de espera.
        :param periodo_id: ID del periodo de espera.
        :param explainer: Explicador SHAP cargado.
        :return: Diccionario con valores SHAP y características.
        """
        # Obtener la fecha actual
        current_date = datetime.now().date()

        # Obtener las variables predictoras
        X = self.get_predictors(periodo_id, current_date)
        if X is None:
            return None

        # Obtener los valores SHAP
        shap_values = explainer.shap_values(X)

        # Convertir a listas nativas para facilitar la serialización
        shap_values_list = shap_values[0].tolist() if isinstance(shap_values, list) else shap_values.tolist()
        X_list = X.flatten().tolist()  # Aplanar y convertir a lista

        # Construir el diccionario de resultados
        result = {
            "shap_values": shap_values_list,
            "features": vars,
            "X": X_list
        }

        print(result)

        return result
    
    def get_predictors(self, periodo_id: int, date: date) -> list:
        # Inicializar la calculadora de puntaje para funcionalidades extra
        calculadora = CalculadoraPuntaje(self.db)

        # Obtener información médica
        medical_info = self.db.query(InformacionMedica).filter(InformacionMedica.periodo_espera_id == periodo_id).order_by(desc(InformacionMedica.fecha_creacion)).first()
        if medical_info is None:
            return
        
        # Obtener información psicosocial
        psicosocial_info = self.db.query(InformacionPsicosocial).filter(InformacionPsicosocial.periodo_espera_id == periodo_id).order_by(desc(InformacionPsicosocial.fecha_creacion)).first()
        if psicosocial_info is None:
            return
        
        # Obtener el conteo de otras patologías (Opat)
        opat_count = (
            self.db.query(DetallePacientePatologia)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo_id)
            .count()
        )

        opat = comorbilityConstant(opat_count)

        # Obtener detalle de diagnósticos (Diag)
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

        diag = calculadora.riesgo_diagnostico(diagnosticos)

        # Obtener el periodo de espera
        p = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if p is None:
            return None

        # Obtener el tiempo máximo de espera
        t_maximo_espera = (
            medical_info.plazo_maximo_cirugia - p.fecha_inicio_espera.date()
        ).days
        
        # Obtener el tiempo en lista de espera
        tList = (date - p.fecha_inicio_espera.date()).days

        # Construir variables dinámicas y normalizarlas
        dynamic_values = [
            medical_info.progresion_severidad,   # Sever
            medical_info.urgencia_relativa,      # Urg
            medical_info.hallazgos_anormales,    # Hanor
            medical_info.desarrollo_comorbilidades, # Com
            psicosocial_info.disminucion_actividad_domestica, # Lfam
            medical_info.otras_limitaciones,     # Olim
            medical_info.trastorno_sueno,        # Tsuen
            medical_info.dolor_eva,              # Dolor
            psicosocial_info.disminucion_habilidad_estudiar  # Dest
        ]

        # Construir X completo usando los valores normalizados 
        X = [
            dynamic_values[0],  # Sever
            dynamic_values[1],  # Urg
            t_maximo_espera, # JClin
            dynamic_values[6],  # Tsuen
            tList,      # Tlist
            medical_info.mejora_cirugia,  # Pis
            dynamic_values[8],  # Dest
            dynamic_values[3],  # Com
            dynamic_values[4],  # Lfam
            dynamic_values[2],  # Hanor
            opat,         # Opat
            diag,         # Diag
            dynamic_values[5],  # Olim
            psicosocial_info.necesita_cuidador, # Ncuid
            psicosocial_info.responsable_cuidado, # Rcuid
            dynamic_values[7],  # Dolor
            psicosocial_info.disminucion_habilidad_trabajar, # Dtrab
            psicosocial_info.residencia, # Acc
            psicosocial_info.dificultad_traslado, # Dtras
            medical_info.cama_cuidado_critico, # Ccrit
        ]

        #print(X)
        #X = self.normalize(X)

        # Asegurar formato 2D
        X = np.array(X)
        if X.ndim == 1:
            X = X.reshape(1, -1)  # convierte [a, b, c] -> [[a, b, c]]

        return X
    
    def load_model(self, model_path: str):
        """
        Carga un modelo de IA desde un archivo.
        Soporta tanto modelos pickle (.pkl, .pickle) como modelos LightGBM nativos (.txt, .bin).

        :param model_path: Ruta al archivo del modelo.
        :return: Modelo cargado.
        """
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"El archivo del modelo no existe: {model_path}")

        ext = os.path.splitext(model_path)[1].lower()

        # --- Caso 1: Modelo en formato LightGBM nativo (.txt o .bin) ---
        if ext in [".txt", ".bin"]:
            try:
                model = lgb.Booster(model_file=model_path)
            except Exception as e:
                raise RuntimeError(f"Error al cargar modelo LightGBM desde {model_path}: {e}")
            return model

        # --- Caso 2: Modelo serializado con pickle (.pkl o .pickle) ---
        elif ext in [".pkl", ".pickle"]:
            try:
                with open(model_path, 'rb') as file:
                    model = pickle.load(file)
            except pickle.UnpicklingError:
                raise ValueError(f"Error al deserializar el archivo pickle: {model_path}")
            except Exception as e:
                raise RuntimeError(f"Ocurrió un error al cargar el modelo pickle: {e}")
            
            if not hasattr(model, "predict"):
                raise TypeError("El modelo cargado no tiene un método 'predict'.")
            return model

        else:
            raise ValueError(f"Formato de archivo no soportado: {ext}")
    
    def load_explainer(self, explainer_path: str):
        """
        Carga un explicador SHAP (TreeExplainer u otro) desde un archivo .pkl o .joblib.
        :param explainer_path: Ruta al archivo del explicador.
        :return: Explicador SHAP cargado.
        """
        if not os.path.exists(explainer_path):
            raise FileNotFoundError(f"El archivo del explicador no existe: {explainer_path}")

        # Intentar primero con joblib (más robusto para objetos grandes)
        try:
            explainer = joblib.load(explainer_path)
        except Exception as joblib_error:
            try:
                # Si falla joblib, intentar con pickle estándar
                with open(explainer_path, 'rb') as file:
                    explainer = pickle.load(file)
            except Exception as pickle_error:
                raise RuntimeError(
                    f"No se pudo cargar el explicador con joblib ({joblib_error}) "
                    f"ni con pickle ({pickle_error})."
                )

        # Validar que sea un explainer válido
        if not hasattr(explainer, "shap_values"):
            raise TypeError("El objeto cargado no parece ser un explainer SHAP válido (falta 'shap_values').")

        return explainer

    def normalize(self, values: list) -> list:
        """
        Normaliza las variables dinámicas usando constantes.
        values: lista de 9 valores correspondientes a dynamic_variables
        """
        import pandas as pd
        df = pd.DataFrame([values], columns=vars)
        df = (df - NORMALIZATION_MEAN) / NORMALIZATION_STD

        return df.values.flatten().tolist()
