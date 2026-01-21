from datetime import date, datetime
import os
from sqlalchemy import desc
from sqlalchemy.orm import Session
from app.const.const import comorbilityConstant, NORMALIZATION_MIN, NORMALIZATION_MAX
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

# Variables utilizadas en el modelo de 20 features (EN EL ORDEN CORRECTO)
vars = [
    "Sever",        # 0 - Progresión y severidad
    "Urg",          # 1 - Urgencia relativa
    "JClin",        # 2 - Tiempo máximo de espera
    "Tsuen",        # 3 - Trastorno del sueño
    "Pis",          # 4 - Probabilidad de mejora con cirugía
    "Dest",         # 5 - Dificultad de estudiar
    "Com",          # 6 - Probabilidad de desarrollar comorbilidades
    "Lfam",         # 7 - Dificultad en actividades familiares
    "Hanor",        # 8 - Hallazgos anormales
    "Opat",         # 9 - Otras patologías
    "Diag",         # 10 - Diagnósticos
    "Olim",         # 11 - Otras limitaciones
    "Ncuid",        # 12 - Necesita cuidador
    "Rcuid",        # 13 - Responsable de cuidado
    "Dolor",        # 14 - Escala de dolor
    "Dtrab",        # 15 - Dificultad de trabajar
    "Acc",          # 16 - Tipo de zona de residencia
    "Dtras",        # 17 - Dificultad para trasladarse
    "Ccrit",        # 18 - Necesidad de cama crítica
    "Tlist",        # 19 - Tiempo en lista de espera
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

        # Obtener las variables predictoras (ya normalizadas)
        X_normalized = self.get_predictors(periodo_id, current_date)
        if X_normalized is None:
            return None

        # ✅ NUEVO: Obtener valores REALES (sin normalizar) para mostrar en frontend
        X_real = self.get_real_values(periodo_id, current_date)
        if X_real is None:
            return None

        print(f"🔍 Tipo de X_normalized: {type(X_normalized)}, Shape: {X_normalized.shape}")
        print(f"🔍 Valores normalizados: {X_normalized}")
        print(f"🔍 Valores reales: {X_real}")

        # Obtener los valores SHAP usando datos normalizados
        shap_values = explainer.shap_values(X_normalized)
        
        print(f"🔍 Tipo de shap_values: {type(shap_values)}")
        
        if isinstance(shap_values, np.ndarray):
            print(f"🔍 Shape de shap_values: {shap_values.shape}")

        # ✅ Convertir SHAP values a lista nativa (array 1D)
        if isinstance(shap_values, list):
            shap_values_flat = [float(val) for val in shap_values[0]]
        else:
            shap_values_flat = [float(val) for val in shap_values.flatten()]

        print(f"🔍 shap_values_flat: {shap_values_flat}")

        # ✅ Usar valores REALES para X_list (no los normalizados)
        X_list = X_real  # Ya es una lista de valores reales
        
        # Aproximar valores a entero donde tenga sentido (solo Diag puede ser decimal en índice 10)
        X_list = [round(x) if i != 10 else x for i, x in enumerate(X_list)]
        
        # ✅ Construir diccionarios feature -> valor
        shap_dict = {feature: shap_val for feature, shap_val in zip(vars, shap_values_flat)}
        X_dict = {feature: x_val for feature, x_val in zip(vars, X_list)}
        
        # ✅ Construir el diccionario con estructura de diccionarios
        result = {
            "features": vars,          # Lista de nombres de variables
            "shap_values": shap_dict,  # Dict: {feature: shap_value}
            "X": X_dict                # Dict: {feature: VALOR_REAL}
        }

        print("=== EXPLAIN OUTPUT ===")
        print(f"Features: {len(result['features'])} variables")
        print(f"SHAP values: {len(result['shap_values'])} features")
        print(f"X values (REALES): {len(result['X'])} features")
        print(f"Sample SHAP: {list(result['shap_values'].items())[:5]}")
        print(f"Sample X: {list(result['X'].items())[:5]}")

        return result
    
    def get_real_values(self, periodo_id: int, date: date) -> list:
        """
        Obtiene los valores REALES (sin normalizar) de las variables.
        Similar a get_predictors pero sin normalización.
        """
        # Inicializar la calculadora de puntaje
        calculadora = CalculadoraPuntaje(self.db)

        # Obtener información médica
        medical_info = self.db.query(InformacionMedica).filter(
            InformacionMedica.periodo_espera_id == periodo_id
        ).order_by(desc(InformacionMedica.fecha_creacion)).first()
        
        if medical_info is None:
            return None
        
        # Obtener información psicosocial
        psicosocial_info = self.db.query(InformacionPsicosocial).filter(
            InformacionPsicosocial.periodo_espera_id == periodo_id
        ).order_by(desc(InformacionPsicosocial.fecha_creacion)).first()
        
        if psicosocial_info is None:
            return None
        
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
            .filter(DetalleDiagnostico.periodo_espera_id == periodo_id)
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
        t_maximo_espera = (medical_info.plazo_maximo_cirugia - p.fecha_inicio_espera.date()).days
        
        # Obtener el tiempo en lista de espera
        tList = (date - p.fecha_inicio_espera.date()).days

        # Construir variables dinámicas
        dynamic_values = [
            medical_info.progresion_severidad,                      # Sever
            medical_info.urgencia_relativa,                         # Urg
            medical_info.hallazgos_anormales,                       # Hanor
            medical_info.desarrollo_comorbilidades,                 # Com
            psicosocial_info.disminucion_actividad_domestica,       # Lfam
            medical_info.otras_limitaciones,                        # Olim
            medical_info.trastorno_sueno,                           # Tsuen
            medical_info.dolor_eva,                                 # Dolor
            psicosocial_info.disminucion_habilidad_estudiar         # Dest
        ]

        # Obtener valor original de Dtrab
        dtrab = psicosocial_info.disminucion_habilidad_trabajar

        # ✅ Construir array de valores REALES (sin normalizar)
        X_real = [
            dynamic_values[0] if dynamic_values[0] is not None else 0,  # Sever
            dynamic_values[1] if dynamic_values[1] is not None else 0,  # Urg
            t_maximo_espera if t_maximo_espera is not None else 0,      # JClin
            dynamic_values[6] if dynamic_values[6] is not None else 0,  # Tsuen
            medical_info.mejora_cirugia if medical_info.mejora_cirugia is not None else 0,  # Pis
            dynamic_values[8] if dynamic_values[8] is not None else 0,  # Dest
            dynamic_values[3] if dynamic_values[3] is not None else 0,  # Com
            dynamic_values[4] if dynamic_values[4] is not None else 0,  # Lfam
            dynamic_values[2] if dynamic_values[2] is not None else 0,  # Hanor
            opat if opat is not None else 0,                             # Opat
            diag if diag is not None else 0,                             # Diag
            dynamic_values[5] if dynamic_values[5] is not None else 0,  # Olim
            psicosocial_info.necesita_cuidador if psicosocial_info.necesita_cuidador is not None else 0,  # Ncuid
            psicosocial_info.responsable_cuidado if psicosocial_info.responsable_cuidado is not None else 0,  # Rcuid
            dynamic_values[7] if dynamic_values[7] is not None else 0,  # Dolor
            dtrab if dtrab is not None else 0,                           # Dtrab
            psicosocial_info.residencia if psicosocial_info.residencia is not None else 0,  # Acc
            psicosocial_info.dificultad_traslado if psicosocial_info.dificultad_traslado is not None else 0,  # Dtras
            medical_info.cama_cuidado_critico if medical_info.cama_cuidado_critico is not None else 0,  # Ccrit
            tList if tList is not None else 0,                           # Tlist
        ]

        return X_real

    def get_predictors(self, periodo_id: int, date: date) -> list:
        # Inicializar la calculadora de puntaje para funcionalidades extra
        calculadora = CalculadoraPuntaje(self.db)

        # Obtener información médica
        medical_info = self.db.query(InformacionMedica).filter(InformacionMedica.periodo_espera_id == periodo_id).order_by(desc(InformacionMedica.fecha_creacion)).first()
        if medical_info is None:
            print(f"❌ No se encontró información médica para periodo_id={periodo_id}")
            return

        
        
        print(f"✅ InformacionMedica encontrada: {medical_info.id}")
        
        # Obtener información psicosocial
        psicosocial_info = self.db.query(InformacionPsicosocial).filter(InformacionPsicosocial.periodo_espera_id == periodo_id).order_by(desc(InformacionPsicosocial.fecha_creacion)).first()
        if psicosocial_info is None:
            print(f"❌ No se encontró información psicosocial para periodo_id={periodo_id}")
            return
        
        print(f"✅ InformacionPsicosocial encontrada: {psicosocial_info.id}")
        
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

        #t_maximo_espera = t_maximo_espera * calculadora.peso_dinamico(date, p.fecha_inicio_espera.date(), "jclin")
        
        # Obtener el tiempo en lista de espera
        tList = (date - p.fecha_inicio_espera.date()).days
        #tList = 0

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

        print(f"🔍 Dynamic values: {dynamic_values}")
        print(f"🔍 t_maximo_espera: {t_maximo_espera}, tList: {tList}")
        print(f"🔍 mejora_cirugia: {medical_info.mejora_cirugia}")
        print(f"🔍 opat: {opat}, diag: {diag}")
        print(f"🔍 necesita_cuidador: {psicosocial_info.necesita_cuidador}")
        print(f"🔍 responsable_cuidado: {psicosocial_info.responsable_cuidado}")
        print(f"🔍 residencia: {psicosocial_info.residencia}")
        print(f"🔍 dificultad_traslado: {psicosocial_info.dificultad_traslado}")
        print(f"🔍 cama_cuidado_critico: {medical_info.cama_cuidado_critico}")

        # Obtener valor original de Dtrab
        dtrab = psicosocial_info.disminucion_habilidad_trabajar  # 0, 1 o 2
        print(f"🔍 dtrab: {dtrab}")

        
        # X ESTATICO
        X = [
            dynamic_values[0] if dynamic_values[0] is not None else 0,  # Sever
            dynamic_values[1] if dynamic_values[1] is not None else 0,  # Urg
            t_maximo_espera if t_maximo_espera is not None else 0, # JClin
            dynamic_values[6] if dynamic_values[6] is not None else 0,  # Tsuen
            medical_info.mejora_cirugia if medical_info.mejora_cirugia is not None else 0,  # Pis
            dynamic_values[8] if dynamic_values[8] is not None else 0,  # Dest
            dynamic_values[3] if dynamic_values[3] is not None else 0,  # Com
            dynamic_values[4] if dynamic_values[4] is not None else 0,  # Lfam
            dynamic_values[2] if dynamic_values[2] is not None else 0,  # Hanor
            opat if opat is not None else 0,         # Opat
            diag if diag is not None else 0,         # Diag
            dynamic_values[5] if dynamic_values[5] is not None else 0,  # Olim
            psicosocial_info.necesita_cuidador if psicosocial_info.necesita_cuidador is not None else 0, # Ncuid
            psicosocial_info.responsable_cuidado if psicosocial_info.responsable_cuidado is not None else 0, # Rcuid
            dynamic_values[7] if dynamic_values[7] is not None else 0,  # Dolor
            dtrab if dtrab is not None else 0, # Dtrab
            psicosocial_info.residencia if psicosocial_info.residencia is not None else 0, # Acc
            psicosocial_info.dificultad_traslado if psicosocial_info.dificultad_traslado is not None else 0, # Dtras
            medical_info.cama_cuidado_critico if medical_info.cama_cuidado_critico is not None else 0, # Ccrit
            tList if tList is not None else 0,      # Tlist
        ]

        """
        X = [
            tList if tList is not None else 0,      # Tlist
            t_maximo_espera if t_maximo_espera is not None else 0, # JClin
            dynamic_values[1] if dynamic_values[1] is not None else 0,  # Urg
            dynamic_values[7] if dynamic_values[7] is not None else 0,  # Dolor
            psicosocial_info.necesita_cuidador if psicosocial_info.necesita_cuidador is not None else 0, # Ncuid
            dynamic_values[5] if dynamic_values[5] is not None else 0,  # Olim
            psicosocial_info.responsable_cuidado if psicosocial_info.responsable_cuidado is not None else 0, # Rcuid
            dynamic_values[3] if dynamic_values[3] is not None else 0,  # Com
            diag if diag is not None else 0,         # Diag
            dynamic_values[2] if dynamic_values[2] is not None else 0,  # Hanor
            dynamic_values[8] if dynamic_values[8] is not None else 0,  # Dest
        ]
        """

        print(f"📊 X values: {','.join(str(int(round(x))) for x in X)}")
        X = self.normalize(X)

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
        Normaliza las variables usando Min-Max normalization.
        Formula: (x - min) / (max - min)
        values: lista de valores correspondientes a las variables en 'vars'
        """
        import pandas as pd
        
        # Crear DataFrame con los valores
        df = pd.DataFrame([values], columns=vars)
        
        # Aplicar normalización Min-Max: (x - min) / (max - min)
        # Seleccionar solo las columnas que están en vars
        min_values = NORMALIZATION_MIN[vars]
        max_values = NORMALIZATION_MAX[vars]
        
        # Normalizar
        df_normalized = (df - min_values) / (max_values - min_values)
        
        # Manejar divisiones por cero (cuando min == max)
        df_normalized = df_normalized.fillna(0)
        
        return df_normalized.values.flatten().tolist()
