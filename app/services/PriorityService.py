# File: app\services\PriorityService.py
# Created: 2025-06-25

import io
import csv
import math
from datetime import datetime, date
from sqlalchemy import asc, desc, or_    
from sqlalchemy.orm import Session
from app.services.PredictorAI import PredictorAI
from app.services.CalculadoraPuntaje import CalculadoraPuntaje
from app.models import (
    PeriodoEspera,
    DetalleDiagnostico,
    DetallePacientePatologia,
    Diagnostico,
    InformacionMedica,
    Patologia,
    Paciente,
    Cirugia,
    Usuario,
    InformacionPsicosocial,
    MedicoPeriodoEspera,
    CausalesEliminacion
)
from app.utils.utilities import Utilities
from typing import Optional
from app.const.const import ROLES
from sqlalchemy import cast, Date
from app.schemas.diagnostic import ShapExplanationResponse


class PriorityService:
    def __init__(self, db: Session, user: Usuario = None):
        self.db = db
        self.user = user
        self.utils = Utilities(db)


    def calcular_puntaje_estatico(self, periodo_id: int) -> float:
        periodo: PeriodoEspera = (
            self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        )
        
        if not periodo:
            raise ValueError(f"No se encontró el periodo con ID {periodo_id}")

        # Validar que exista información médica
        info_medica = (
            self.db.query(InformacionMedica)
            .filter(InformacionMedica.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionMedica.fecha_creacion))
            .first()
        )
        
        if not info_medica:
            raise ValueError(
                f"El periodo {periodo_id} no tiene información médica registrada. "
                "Por favor, complete la información médica antes de priorizar."
            )
        
        if not info_medica.plazo_maximo_cirugia:
            raise ValueError(
                f"El periodo {periodo_id} no tiene plazo máximo de cirugía definido. "
                "Por favor, complete este campo en la información médica."
            )
        
        # Validar que exista información psicosocial
        info_psicosocial = (
            self.db.query(InformacionPsicosocial)
            .filter(InformacionPsicosocial.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionPsicosocial.fecha_creacion))
            .first()
        )
        
        if not info_psicosocial:
            raise ValueError(
                f"El periodo {periodo_id} no tiene información psicosocial registrada. "
                "Por favor, complete la información psicosocial antes de priorizar."
            )
        
        # Validar que existan diagnósticos
        diagnosticos = (
            self.db.query(DetalleDiagnostico)
            .filter(DetalleDiagnostico.periodo_espera_id == periodo_id)
            .all()
        )
        
        if not diagnosticos:
            raise ValueError(
                f"El periodo {periodo_id} no tiene diagnósticos registrados. "
                "Por favor, agregue al menos un diagnóstico antes de priorizar."
            )

        puntaje = CalculadoraPuntaje(self.db).static_score(periodo_id)
        
        if puntaje is None:
            raise ValueError(
                f"No se pudo calcular el puntaje estático para el periodo {periodo_id}. "
                "Verifique que toda la información esté completa."
            )
        
        periodo.ingreso_score = puntaje

        self.db.commit()
        self.db.refresh(periodo)

        posicion = self.actualizar_lista_priorizada(periodo_id)
        
        if posicion is None:
            raise ValueError(
                f"No se pudo actualizar la lista priorizada para el periodo {periodo_id}."
            )
        
        return int(math.ceil(posicion / 10))
    
    def actualizar_lista_prediccion(self, periodo_id: Optional[int] = None, app_state = None) -> None:
        query = self.db.query(PeriodoEspera)

        query = query.filter(
                PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None
            ).all()

        predictor = PredictorAI(self.db)

        # Usar modelo global si está disponible
        if app_state and hasattr(app_state, 'ml_model') and app_state.ml_model is not None:
            modelo = app_state.ml_model
        else:
            # Fallback: cargar modelo si no está disponible
            modelo = predictor.load_model('modelo-ai/optimized_lgbm_model.txt')

        periodos = []
        for i in range(len(query)):
            dinamico = PredictorAI(self.db).predict(
                query[i].id, date.today(), modelo
            )
            
            periodos.append(
                {"periodo_id": query[i].id, "score": dinamico + query[i].ingreso_score}
            )
            # print(query[i].id)
            

        periodos.sort(key=lambda x: x["score"], reverse=True)

        pos = None
        for p in periodos:
            self.db.query(PeriodoEspera).filter(
                PeriodoEspera.id == p["periodo_id"]
            ).update({"posicion_lista": periodos.index(p) + 1})
            self.db.commit()
            if p["periodo_id"] == periodo_id:
                pos = periodos.index(p) + 1
        
        return pos

    def interpretar_puntaje(self, periodo_id: Optional[int], app_state = None) -> dict:
        predictor = PredictorAI(self.db)
        
        # Usar explainer global si está disponible
        if app_state and hasattr(app_state, 'shap_explainer') and app_state.shap_explainer is not None:
            explainer = app_state.shap_explainer
        else:
            # Fallback: cargar explainer si no está disponible
            explainer = predictor.load_explainer('modelo-ai/SHAP-explainer.pkl')

        SHAP_values = predictor.explain(periodo_id, explainer)

        return SHAP_values


    def actualizar_lista_priorizada(self, periodo_id: Optional[int] = None) -> None:
        query = self.db.query(PeriodoEspera)
        query = query.filter(
            PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None
        ).all()

        periodos = []
        for i in range(len(query)):
            try:
                dinamico = CalculadoraPuntaje(self.db).dynamic_score(
                    query[i].id, date.today()
                )
                
                # 🔹 Validar que el puntaje dinámico no sea None
                if dinamico is None:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"⚠️ dynamic_score retornó None para periodo {query[i].id}, usando 0 como fallback")
                    dinamico = 0.0
                
                # 🔹 Validar que ingreso_score no sea None
                ingreso_score = query[i].ingreso_score if query[i].ingreso_score is not None else 0.0
                
                periodos.append(
                    {"periodo_id": query[i].id, "score": dinamico + ingreso_score}                
                )
            except Exception as e:
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"❌ Error al calcular puntaje para periodo {query[i].id}: {str(e)}")
                # Usar valores por defecto si hay error
                ingreso_score = query[i].ingreso_score if query[i].ingreso_score is not None else 0.0
                periodos.append(
                    {"periodo_id": query[i].id, "score": ingreso_score}
                )

        periodos.sort(key=lambda x: x["score"], reverse=True)

        pos = None
        for p in periodos:
            self.db.query(PeriodoEspera).filter(
                PeriodoEspera.id == p["periodo_id"]
            ).update({"posicion_lista": periodos.index(p) + 1})
            self.db.commit()

            if p["periodo_id"] == periodo_id:
                pos = periodos.index(p) + 1
        return pos


    def get_priority_list(self, page: int, limit: int, filters: dict) -> list[dict]:
        query = self.db.query(PeriodoEspera).join(PeriodoEspera.paciente)
        query = query.filter(
            PeriodoEspera.active == True,
            PeriodoEspera.posicion_lista != None
        )

        if self.user is not None and self.user.rol == ROLES.MEDICO:
            query = query.join(PeriodoEspera.medico_periodos)
            query = query.filter(MedicoPeriodoEspera.medico_id == self.user.id)

        if filters.get("search"):
            search_term = f"%{filters['search']}%"
            query = query.filter(
                or_(
                    Paciente.nombre.ilike(search_term),
                    Paciente.rut.ilike(search_term),
                    Paciente.ficha_clinica.ilike(search_term)
                )
            )

        # Ordenamiento
        query = query.order_by(asc(PeriodoEspera.posicion_lista))

        # Paginación
        skip = (page - 1) * limit
        total_count = query.count()
        total_pages = math.ceil(total_count / limit) if limit else 1
        current_page = (skip // limit) + 1 if limit else 1

        lista = []
        for periodo in query.offset(skip).limit(limit).all():
            paciente: Paciente = periodo.paciente
            info_clinica: InformacionMedica = (
                self.db.query(InformacionMedica)
                .filter(InformacionMedica.periodo_espera_id == periodo.id)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .first()
            )

            has_none_diagnostico = any(
                getattr(detalle, "diagnostico", None) is None
                or getattr(getattr(detalle, "diagnostico", None), "nombre", None) is None
                for detalle in periodo.detalle_diagnostico
            )

            lista.append(
                {
                    "id": paciente.id,
                    "posicion": periodo.posicion_lista,
                    "periodo_id": periodo.id,
                    "nombre": paciente.nombre,
                    "ficha_clinica": paciente.ficha_clinica,
                    "rut": paciente.rut,
                    "fecha_ingreso": periodo.fecha_inicio_espera,
                    "tiempo_espera": int(
                        (datetime.now().date() - periodo.fecha_inicio_espera.date()).days
                    ),
                    "tiempo_maximo_espera": int(
                        (info_clinica.plazo_maximo_cirugia - date.today()).days
                    ),
                    "vulnerabilidad": (
                        (date.today() - periodo.fecha_inicio_espera.date()).days
                        / (
                            info_clinica.plazo_maximo_cirugia
                            - periodo.fecha_inicio_espera.date()
                        ).days
                    ),
                    "comges": self.utils.is_comges(periodo.fecha_inicio_espera.date()),
                    "has_none_diagnostico": has_none_diagnostico,
                }
            )

        return {
            "data": lista,
            "total": total_count,
            "limit": limit,
            "current_page": current_page,
            "total_pages": total_pages,
        }


    def getPriorityListCSV(self):
        priority_list: list[PeriodoEspera] = self.db.query(PeriodoEspera)
        priority_list = priority_list.join(PeriodoEspera.paciente)
        priority_list = priority_list.join(PeriodoEspera.detalle_diagnostico)
        priority_list = priority_list.filter(
            PeriodoEspera.active == True, PeriodoEspera.posicion_lista != None
        )
        priority_list = priority_list.order_by(asc(PeriodoEspera.posicion_lista))
        priority_list = priority_list.all()

        csv_buffer = io.StringIO()  # Crear buffer vacío para el CSV
        csv_buffer.write("\ufeff")
        writer = csv.writer(csv_buffer, delimiter=";")

        writer.writerow(
            [
                "Posicion",
                "Paciente",
                "Edad",
                "N° de Ficha",
                "Rut",
                "Fecha de Ingreso",
                "Tiempo Espera",
                "Tiempo Máximo de Espera",
                "Vulnerabilidad",
                "COMGES",
                "Patologias",
                "Equipo Especial",
                "Insumos Especiales",
                "Diagnosticos",
                "Detalle Diagnostico",
            ]
        )

        for periodo in priority_list:
            paciente: Paciente = periodo.paciente
            info_medica: InformacionMedica = (
                self.db.query(InformacionMedica)
                .filter(InformacionMedica.periodo_espera_id == periodo.id)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .first()
            )

            det_diagnosticos: list[DetalleDiagnostico] = periodo.detalle_diagnostico
            diagnosticos: list[Diagnostico] = [
                diagnostico.diagnostico for diagnostico in det_diagnosticos
            ]
            diagnosticos = [d.nombre.lower() for d in diagnosticos]

            det_patologia: list[DetallePacientePatologia] = periodo.detalle_patologia
            patologias: list[Patologia] = [
                patologia.patologia for patologia in det_patologia
            ]
            patologias = [p.nombre.lower() for p in patologias]

            COMGES = "Sí" if self.utils.is_comges(periodo.fecha_inicio_espera.date()) else "No"
            vulnerabilidad = CalculadoraPuntaje.vulneability(
                periodo.fecha_inicio_espera.date(),
                date.today(),
                info_medica.plazo_maximo_cirugia,
                info_medica.urgencia_relativa,
            )

            writer.writerow(
                [
                    periodo.posicion_lista,  # Posicion
                    paciente.nombre,  # Paciente
                    paciente.edad,  # Edad
                    paciente.ficha_clinica,  # Ficha Clinica
                    paciente.rut,  # Rut
                    periodo.fecha_inicio_espera.date(),  # Fecha de Ingreso
                    int(
                        (
                            datetime.now().date() - periodo.fecha_inicio_espera.date()
                        ).days
                    ),  # Tiempo de Espera
                    int(
                        (info_medica.plazo_maximo_cirugia - datetime.now().date()).days
                    ),  # Tiempo maximo de espera
                    str(round(vulnerabilidad, 5)).replace(".", ","),  # Vulneravilidad
                    COMGES,  # COMGES
                    patologias,  # Patologias
                    info_medica.equipo_especial,  # Equipo Especial
                    info_medica.insumo_especial,  # Insumos Especiales
                    diagnosticos,  # Diagnosticos
                    periodo.detalle,  # Detalle de Diagnostico
                ]
            )

        csv_buffer.seek(0)  # Volver al inicio para leer después
        return csv_buffer


    def getDetails(self, periodo_id: int):
        periodo: PeriodoEspera = (
            self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        )

        detalle_diagnostico: list[DetalleDiagnostico] = periodo.detalle_diagnostico
        diagnosticos: list[Diagnostico] = [
            diagnostico.diagnostico for diagnostico in detalle_diagnostico
        ]
        diagnosticos: list[Diagnostico] = [
            diagnostico.nombre for diagnostico in diagnosticos
        ]

        detalle_patologias: list[DetallePacientePatologia] = periodo.detalle_patologia
        patologias: list[Patologia] = [
            patologia.patologia for patologia in detalle_patologias
        ]
        patologias: list[Patologia] = [patologia.nombre for patologia in patologias]

        medical_info: InformacionMedica = (
            self.db.query(InformacionMedica)
            .filter(InformacionMedica.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionMedica.fecha_creacion))
            .first()
        )
        equipo, insumo = medical_info.equipo_especial, medical_info.insumo_especial

        return diagnosticos, patologias, equipo, insumo, periodo.detalle


    def get_surgeries_programmed(self, skip: int, limit: int, search: Optional[str] = None) -> list[Cirugia]:
        l = self.db.query(Cirugia).join(Cirugia.periodo_espera).join(PeriodoEspera.paciente)
        l = l.filter(Cirugia.estado_cirugia == "Programado")
        
        if self.user is not None and self.user.rol == ROLES.MEDICO:
            l = l.join(PeriodoEspera.medico_periodos).filter(MedicoPeriodoEspera.medico_id == self.user.id)
        
        # 🔍 Filtro de búsqueda
        if search:
            search_term = f"%{search}%"
            l = l.filter(
                or_(
                    Paciente.nombre.ilike(search_term),
                    Paciente.rut.ilike(search_term),
                    Paciente.ficha_clinica.ilike(search_term)
                )
            )
        
        l = l.order_by(asc(Cirugia.fecha_programada))
        total = l.count()
        resultados = l.offset(skip).limit(limit).all()
        
        return resultados, total


    def getSelectedPacient(self, skip: int, limit: int, search: Optional[str] = None):
        cirugias, total = self.get_surgeries_programmed(skip, limit, search)

        response = []

        for c in cirugias:
            cirugia: Cirugia = c
            periodo: PeriodoEspera = cirugia.periodo_espera
            paciente: Paciente = periodo.paciente
            medical: InformacionMedica = (
                self.db.query(InformacionMedica)
                .filter(InformacionMedica.periodo_espera_id == periodo.id)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .first()
            )

            diagnosticos: list[DetalleDiagnostico] = periodo.detalle_diagnostico
            diagnosticos: list[Diagnostico] = [
                diagnostico.diagnostico for diagnostico in diagnosticos
            ]
            has_none_diagnostico = any(
                getattr(d, "diagnostico", None) is None
                or getattr(getattr(d, "diagnostico", None), "nombre", None) is None
                for d in periodo.detalle_diagnostico
            )

            patologias: list[DetallePacientePatologia] = periodo.detalle_patologia
            patologias: list[Patologia] = [
                patologia.patologia for patologia in patologias
            ]

            response.append(
                {
                    "periodo_id": periodo.id,
                    "cirugia_id": cirugia.id,
                    "nombre": paciente.nombre,
                    "ficha_clinica": paciente.ficha_clinica,
                    "rut": paciente.rut,
                    "fecha_ingreso": periodo.fecha_inicio_espera.date(),
                    "fecha_cirugia": cirugia.fecha_programada,
                    "tiempo_espera": int(
                        (
                            datetime.now().date() - periodo.fecha_inicio_espera.date()
                        ).days
                    ),
                    "tiempo_maximo_espera": int(
                        (medical.plazo_maximo_cirugia - datetime.now().date()).days
                    ),
                    "vulnerabilidad": (
                        (
                            datetime.now().date() - periodo.fecha_inicio_espera.date()
                        ).days
                    )
                    / int(
                        (
                            medical.plazo_maximo_cirugia
                            - periodo.fecha_inicio_espera.date()
                        ).days
                    ),
                    "diagnosticos": [d.nombre.title() for d in diagnosticos if d and hasattr(d, 'nombre') and d.nombre is not None],
                    "patologias": [p.nombre.title() for p in patologias],
                    "equipo": medical.equipo_especial,
                    "insumo": medical.insumo_especial,
                    "detalle": periodo.detalle,
                    "comges": self.utils.is_comges(periodo.fecha_inicio_espera.date()),
                    "has_none_diagnostico": has_none_diagnostico,
                }
            )

        return response, total


    def get_surgeries_cancelled(self, skip: int, limit: int, search: Optional[str] = None) -> list[Cirugia]:
        """
        Obtiene períodos cerrados (con causal definitiva, excluyendo retornos a lista).
        Excluye causales de retorno que mantienen período activo (causal numero 15).
        """
        lista = self.db.query(PeriodoEspera).join(PeriodoEspera.paciente)
        
        if self.user is not None and self.user.rol == ROLES.MEDICO:
            lista = lista.join(PeriodoEspera.medico_periodos).filter(MedicoPeriodoEspera.medico_id == self.user.id)
        
        # Filtro: tiene causal BUT no es una causal de retorno (numero 15)
        # Obtener causales con numero == 15 de la BD
        causales_retorno = self.db.query(CausalesEliminacion).filter(
            CausalesEliminacion.numero == 15
        ).all()
        
        lista = lista.filter(PeriodoEspera.causal != None)
        
        # Excluir nombres de causales de retorno
        for causal_retorno in causales_retorno:
            lista = lista.filter(PeriodoEspera.causal != causal_retorno.nombre)
        
        # 🔍 Filtro de búsqueda
        if search:
            search_term = f"%{search}%"
            lista = lista.filter(
                or_(
                    Paciente.nombre.ilike(search_term),
                    Paciente.rut.ilike(search_term),
                    Paciente.ficha_clinica.ilike(search_term)
                )
            )
        
        lista = lista.order_by(desc(PeriodoEspera.fecha_salida))
        total = lista.count()
        resultados = lista.offset(skip).limit(limit).all()
        
        return resultados, total


    def getEliminatedPacient(self, skip: int, limit: int, search: Optional[str] = None):
        periodos, total = self.get_surgeries_cancelled(skip, limit, search)

        response = []

        for p in periodos:
            periodo: PeriodoEspera = p
            cirugias: list[Cirugia] = periodo.cirugias
            paciente: Paciente = periodo.paciente

            # Elegir la cirugía más reciente si existe
            cirugia: Cirugia | None = None
            if cirugias:
                cirugia = max(cirugias, key=lambda c: c.id)

            response.append(
                {
                    "id": cirugia.id if cirugia else None,
                    "nombre": paciente.nombre,
                    "rut": paciente.rut,
                    "ficha_clinica": paciente.ficha_clinica,
                    "fecha_ingreso": periodo.fecha_inicio_espera.date(),
                    "fecha_cirugia": cirugia.fecha_programada.date() if cirugia else None,
                    "causal_salida": periodo.causal,
                    "fecha_salida": periodo.fecha_salida.date() if periodo.fecha_salida else None,
                }
            )

        return response, total

    def obtener_periodos_diagnosticos_paciente(self, paciente_id: int):
        """
        Obtiene todos los periodos activos del paciente con sus diagnósticos y posiciones en la lista.
        Retorna una lista con el formato:
        [
            {
                "periodo_id": int,
                "posicion_lista": int,
                "diagnosticos": ["nombre1", "nombre2", ...],
                "detalle": str
            }
        ]
        """
        periodos = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active == True,
                PeriodoEspera.posicion_lista != None
            )
            .order_by(asc(PeriodoEspera.posicion_lista))
            .all()
        )

        resultado = []
        for periodo in periodos:
            # Obtener diagnósticos del periodo
            detalles_diagnosticos = (
                self.db.query(DetalleDiagnostico)
                .filter(DetalleDiagnostico.periodo_espera_id == periodo.id)
                .all()
            )
            
            diagnosticos = [
                detalle.diagnostico.nombre.title() 
                for detalle in detalles_diagnosticos
            ]

            resultado.append({
                "periodo_id": periodo.id,
                "posicion_lista": periodo.posicion_lista,
                "diagnosticos": diagnosticos,
                "detalle": periodo.detalle
            })

        return resultado

