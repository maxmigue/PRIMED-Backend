# File: app\services\IndicadorService.py
# Created: 2025-07-12

from sqlalchemy import asc, desc, or_, cast, Date
from sqlalchemy.orm import Session
from app.models import (
    PeriodoEspera,
    Paciente,
    InformacionMedica,
    InformacionPsicosocial,
    DetalleDiagnostico,
    Diagnostico,
    MedicoPeriodoEspera,
    Cirugia,
    Usuario,
)
from app.services.CalculadoraPuntaje import CalculadoraPuntaje
from app.services.UsuarioService import UsuarioService
from datetime import datetime, date, timedelta
from statistics import mean, median, StatisticsError
from typing import Optional
from app.const.const import ROLES
import calendar


class IndicadorService:
    def __init__(self, db: Session, user: Usuario = None):
        self.db = db
        self.user = user

    def pacientes_labels(self, medico_id: Optional[int] = None):
        periodos: list[PeriodoEspera] = (
            self.db.query(PeriodoEspera)
            .join(Paciente)
            .filter(PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None)
        )

        if medico_id is not None:
            periodos = periodos.join(MedicoPeriodoEspera).filter(
                MedicoPeriodoEspera.medico_id == medico_id
            )
        periodos = periodos.order_by(asc(Paciente.nombre)).all()
        return [
            {"periodo_id": p.id, "label": f"{p.paciente.rut} - {p.paciente.nombre}"}
            for p in periodos
        ]

    def dias_representativos_mes(self, mes: int, anio: int):
        hoy = date.today()
        ultimo_dia = calendar.monthrange(anio, mes)[1]
        dias = sorted(
            set(
                [
                    1,
                    max(1, ultimo_dia // 4),
                    max(1, ultimo_dia // 2),
                    max(1, (ultimo_dia // 4) * 3),
                    ultimo_dia,
                ]
            )
        )
        # Filtra días que no excedan la fecha actual
        dias_validos = [
            dia
            for dia in dias
            if (anio < hoy.year)
            or (anio == hoy.year and mes < hoy.month)
            or (anio == hoy.year and mes == hoy.month and dia <= hoy.day)
        ]
        return dias_validos

    def fechas_representativas_rango(self, fecha_inicio: date, fecha_fin: date):
        total_dias = (fecha_fin - fecha_inicio).days
        if total_dias < 0:
            return []  # rango inválido

        puntos = [
            0,
            max(0, total_dias // 4),
            max(0, total_dias // 2),
            max(0, (total_dias * 3) // 4),
            total_dias,
        ]

        # Evita fechas fuera del rango o duplicadas
        fechas = sorted(
            set(
                fecha_inicio + timedelta(days=offset)
                for offset in puntos
                if 0 <= offset <= total_dias
            )
        )
        return fechas

    #### 1. Evolución tiempo de espera por paciente ####
    def tiempo_espera_top(self, medico_id: Optional[int] = None):

        query = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.active == True,
            PeriodoEspera.posicion_lista != None,
        )

        if medico_id is not None:
            query = query.join(PeriodoEspera.medico_periodos).filter(
                MedicoPeriodoEspera.medico_id == medico_id
            )

        periodos: list[PeriodoEspera] = query.order_by(
            asc(PeriodoEspera.posicion_lista)
        ).all()

        lista_tiempo_espera = []
        top_pacientes = []

        for p in periodos:
            dias_espera = (datetime.today().date() - p.fecha_inicio_espera.date()).days
            lista_tiempo_espera.append(dias_espera)
            top_pacientes.append(self.tiempo_espera_by_periodo(p.id))

        promedio = mean(lista_tiempo_espera) if lista_tiempo_espera else 0
        mediana = median(lista_tiempo_espera) if lista_tiempo_espera else 0
        
        labels = self.pacientes_labels(medico_id) if medico_id is not None else self.pacientes_labels()

        return {
            "promedio": promedio.__round__(2),
            "mediana": mediana.__round__(2),
            "pacientes": top_pacientes[:15],
            "labels": labels,
            "medicos": UsuarioService(self.db).get_medicos_labels(),
        }

    def tiempo_espera_by_periodo(self, periodo_id: int):
        periodo = (
            self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        )
        paciente: Paciente = periodo.paciente
        return {
            "nombre": paciente.nombre,
            "rut": paciente.rut,
            "posicion": periodo.posicion_lista,
            "tiempo_espera": int(
                (datetime.today().date() - periodo.fecha_inicio_espera.date()).days
            ),
        }

    #### 2. Evolución de la vulnerabilidad en relación al tiempo de ingreso por paciente ####
    def evolucion_vulnerabilidad_top(
        self, mes: int, anio: int, medico_id: Optional[int] = None
    ):
        periodos: list[PeriodoEspera] = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.active == True, PeriodoEspera.posicion_lista != None
        )

        if self.user.rol == ROLES.MEDICO:
            periodos = periodos.join(PeriodoEspera.medico_periodos).filter(
                MedicoPeriodoEspera.medico_id == self.user.id
            )
        if medico_id is not None:
            periodos = periodos.join(PeriodoEspera.medico_periodos).filter(
                MedicoPeriodoEspera.medico_id == medico_id
            )

        periodos = periodos.order_by(asc(PeriodoEspera.posicion_lista)).all()

        dias = self.dias_representativos_mes(mes, anio)
        resultados = []

        for d in dias:
            fecha_actual = date(anio, mes, d)
            if fecha_actual >= date.today():
                break

            vulnerabilidad = []
            top_pacientes = []

            for p in periodos:
                if p.fecha_inicio_espera.date() <= fecha_actual:
                    info_medica: InformacionMedica = (
                        self.db.query(InformacionMedica)
                        .filter(InformacionMedica.periodo_espera_id == p.id)
                        .order_by(desc(InformacionMedica.fecha_creacion))
                        .first()
                    )

                    if not info_medica:
                        continue

                    # Validar que el denominador sea positivo
                    plazo_max = info_medica.plazo_maximo_cirugia
                    dias_totales = (plazo_max - p.fecha_inicio_espera.date()).days
                    if dias_totales <= 0:
                        continue

                    v = (
                        fecha_actual - p.fecha_inicio_espera.date()
                    ).days / dias_totales
                    vulnerabilidad.append(v)

                    paciente: Paciente = p.paciente
                    top_pacientes.append(
                        {
                            "nombre": paciente.nombre,
                            "rut": paciente.rut,
                            "posicion": p.posicion_lista,
                            "vulnerabilidad": round(v, 2),
                        }
                    )

            if vulnerabilidad:
                media_valor = round(mean(vulnerabilidad), 2)
                mediana_valor = round(median(vulnerabilidad), 2)
            else:
                media_valor = 0
                mediana_valor = 0

            resultados.append(
                {
                    "dia": d,
                    "media": media_valor,
                    "mediana": mediana_valor,
                    "pacientes": top_pacientes[:15],
                }
            )

        return {
            "pacientes": resultados,
            "labels": self.pacientes_labels(medico_id) if medico_id is not None else self.pacientes_labels(),
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
        }

    def evolucion_vulnerabilidad_by_periodo(self, periodo_id: int, mes: int, anio: int):
        periodo = (
            self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        )
        paciente: Paciente = periodo.paciente

        medical = (
            self.db.query(InformacionMedica)
            .filter(
                InformacionMedica.periodo_espera_id == periodo.id,
            )
            .order_by(desc(InformacionMedica.fecha_creacion))
            .first()
        )

        response = {
            "Nombre": paciente.nombre,
            "Rut": paciente.rut,
            "Posicion": periodo.posicion_lista,
        }

        if not medical or date.today().month < mes:
            response["Vulnerabilidad"] = [0, 0, 0, 0, 0]
            return response

        plazo_maximo = medical.plazo_maximo_cirugia

        vulnerabilidades = []
        for dia in self.fechas_representativas_rango(
            periodo.fecha_inicio_espera.date(),
            (
                date.today()
                if date.today().month == mes
                else date(anio, mes, calendar.monthrange(anio, mes)[1])
            ),
        ):
            vulnerabilidades.append(
                {
                    "dia": dia,
                    "vulnerabilidad": (dia - periodo.fecha_inicio_espera.date()).days
                    / (plazo_maximo - periodo.fecha_inicio_espera.date()).days,
                }
            )

        response["Vulnerabilidad"] = vulnerabilidades
        return response

    #### 3. Evolución de puntuación por paciente ####
    def evolucion_puntuacion_top(self, medico_id: Optional[int] = None):
        periodos = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None
        )

        if medico_id is not None:
            periodos = periodos.join(MedicoPeriodoEspera).filter(
                MedicoPeriodoEspera.medico_id == medico_id
            )

        periodos = periodos.order_by(desc(PeriodoEspera.ingreso_score)).limit(15).all()

        puntajes = []
        for p in periodos:
            paciente: Paciente = p.paciente
            puntajes.append(
                {
                    "paciente": paciente.nombre,
                    "rut": paciente.rut,
                    "puntaje": self.puntuacion_by_periodo(p.id, date.today())
                    + p.ingreso_score,
                }
            )
            pass

        mediana, media = self.media_mediana_puntuacion()

        return {
            "labels": self.pacientes_labels(medico_id) if medico_id is not None else self.pacientes_labels(),
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
            "resultados": puntajes,
            "mediana": mediana,
            "media": media,
        }

    def evolucion_puntuacion_periodo(self, periodo_id: int):

        query = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id)
        periodo = query.first()

        periodo = query.first()
        if not periodo or not periodo.fecha_inicio_espera:
            return []

        fechas = self.fechas_representativas_rango(
            periodo.fecha_inicio_espera.date(), date.today()
        )

        resultados = []
        for fecha in fechas:
            dynamic_score = self.puntuacion_by_periodo(periodo.id, fecha)
            if dynamic_score is not None:
                resultados.append(
                    {"puntaje": dynamic_score + periodo.ingreso_score, "fecha": fecha}
                )

        return resultados

    def puntuacion_by_periodo(self, periodo_id: int, fecha_calculo: date):
        return CalculadoraPuntaje(self.db).dynamic_score(periodo_id, fecha_calculo)

    def media_mediana_puntuacion(self):
        periodos = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None)
            .all()
        )

        dynamic_scores = []
        for p in periodos:
            dynamic_scores.append(
                self.puntuacion_by_periodo(p.id, date.today()) + p.ingreso_score
            )

        return median(dynamic_scores), mean(dynamic_scores)

    #### 4. % de pacientes que superan su Tmax ####
    def pacientes_superan_tmax(self, medico_id: Optional[int] = None):
        resultados_medicos = self._calcular_resultados_por_medico()
        resultado_general = self._calcular_resultado_general()
        top_3 = self._obtener_top_3_menor_tmax(resultados_medicos)
        if self.user is not None and self.user.rol == ROLES.MEDICO:
            resultado_medico = self._buscar_resultado_de_medico(
                resultados_medicos, self.user.id
            )
        else:
            resultado_medico = self._buscar_resultado_de_medico(
                resultados_medicos, medico_id
            )

        return {
            "general": resultado_general,
            "top_3_menor_tmax": top_3,
            "medico": resultado_medico,
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
        }

    def _calcular_resultado_general(self):
        periodos = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.active == True, PeriodoEspera.ingreso_score != None)
            .all()
        )

        superan = 0
        no_superan = 0

        for p in periodos:
            medical = (
                self.db.query(InformacionMedica)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .filter(InformacionMedica.periodo_espera_id == p.id)
                .first()
            )
            if medical:
                if medical.plazo_maximo_cirugia < date.today():
                    superan += 1
                else:
                    no_superan += 1

        return {
            "superan_tmax": superan,
            "no_superan_tmax": no_superan,
        }

    def _calcular_resultados_por_medico(self):
        medicos = (
            self.db.query(Usuario)
            .filter(or_(Usuario.rol == ROLES.MEDICO, Usuario.rol == ROLES.JEFE))
            .all()
        )

        resultados = []

        for medico in medicos:
            resultado = self.pacientes_superan_tmax_by_medico(medico.id)
            total = resultado["superan_tmax"] + resultado["no_superan_tmax"]
            resultados.append(
                {
                    "medico_id": medico.id,
                    "nombre": medico.nombre,
                    "superan_tmax": resultado["superan_tmax"],
                    "no_superan_tmax": resultado["no_superan_tmax"],
                    "total": total,
                }
            )

        return resultados

    def _obtener_top_3_menor_tmax(self, resultados_medicos):
        return sorted(resultados_medicos, key=lambda x: x["superan_tmax"])[:3]

    def _buscar_resultado_de_medico(self, resultados_medicos, medico_id):
        if medico_id is None:
            return None
        return next(
            (r for r in resultados_medicos if r["medico_id"] == medico_id), None
        )

    def pacientes_superan_tmax_by_medico(self, medico_id: Optional[int] = None):
        periodos = self.db.query(PeriodoEspera)
        periodos = periodos.join(MedicoPeriodoEspera)
        periodos = periodos.filter(PeriodoEspera.active == True)
        periodos = periodos.filter(PeriodoEspera.ingreso_score != None)
        if medico_id is not None:
            periodos = periodos.filter(MedicoPeriodoEspera.medico_id == medico_id)
        

        superan_tmax = 0
        no_superan_tmax = 0
        for p in periodos:
            medical = (
                self.db.query(InformacionMedica)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .filter(InformacionMedica.periodo_espera_id == p.id)
                .first()
            )
            if medical.plazo_maximo_cirugia > date.today():
                no_superan_tmax += 1
            else:
                superan_tmax += 1
                
        return {"superan_tmax": superan_tmax, "no_superan_tmax": no_superan_tmax}

    #### 5. Promedio de días de espera para cirugía según diagnóstico ####
    def promedio_espera_diagnostico(self, medico_id: Optional[int]):
        fecha_actual = date.today()
        dias = self.dias_representativos_mes(fecha_actual.month, fecha_actual.year)
        fecha = [date(fecha_actual.year, fecha_actual.month, dia) for dia in dias][-1]

        diagnosticos_base = (
            self.db.query(Diagnostico).order_by(asc(Diagnostico.nombre)).all()
        )
        diagnosticos = []

        for diag in diagnosticos_base:
            # Nueva query individual para cada diagnóstico
            contador = (
                self.db.query(PeriodoEspera)
                .join(DetalleDiagnostico)
                .filter(
                    DetalleDiagnostico.diagnostico_id == diag.id,
                    PeriodoEspera.fecha_inicio_espera <= fecha,
                    or_(
                        PeriodoEspera.fecha_fin_espera == None,
                        PeriodoEspera.fecha_fin_espera > fecha,
                    ),
                )
            )

            if medico_id is not None:
                contador = contador.join(MedicoPeriodoEspera).filter(
                    MedicoPeriodoEspera.medico_id == medico_id
                )

            if self.user is not None and self.user.rol == ROLES.MEDICO:
                contador = contador.join(MedicoPeriodoEspera).filter(
                    MedicoPeriodoEspera.medico_id == self.user.id
                )

            ocurrencias = contador.count()
            if ocurrencias == 0:
                continue

            diagnosticos.append(
                {
                    "id": diag.id,
                    "nombre": diag.nombre.capitalize(),
                    "ocurrencia": ocurrencias,
                    "promedio": self.promedio_dias_por_diagnostico(
                        fecha, diag.id, medico_id
                    ).__round__(2),
                }
            )

        return {
            "diagnosticos": sorted(
                diagnosticos, key=lambda d: d["promedio"], reverse=True
            ),
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
        }

    def promedio_dias_por_diagnostico(
        self, fecha: date, diagnostico_id: int, medico_id: Optional[int]
    ):
        periodos = (
            self.db.query(PeriodoEspera)
            .join(DetalleDiagnostico)
            .filter(DetalleDiagnostico.diagnostico_id == diagnostico_id)
        )
        periodos = periodos.filter(PeriodoEspera.fecha_inicio_espera <= fecha)
        periodos = periodos.filter(
            or_(
                PeriodoEspera.fecha_fin_espera == None,
                PeriodoEspera.fecha_fin_espera > fecha,
            )
        )

        if medico_id is not None:
            periodos = periodos.join(MedicoPeriodoEspera).filter(
                MedicoPeriodoEspera.medico_id == medico_id
            )

        periodos = periodos.all()

        dias = 0

        for p in periodos:
            dias += (fecha - p.fecha_inicio_espera.date()).days

        return dias / len(periodos) if len(periodos) > 0 else 0

    #### 6. % de círugias programadas según puntaje total del modelo ####
    def cirugias_programadas_puntaje(
        self, mes: int, anio: int, medico_id: Optional[int]
    ):
        dias = [
            date(anio, mes, dia) for dia in self.dias_representativos_mes(mes, anio)
        ]

        if len(dias) <= 1:
            return

        periodos = []
        for i in range(len(dias) - 1):
            query = (
                self.db.query(Cirugia)
                .join(PeriodoEspera)
                .join(MedicoPeriodoEspera)
                .filter(
                    PeriodoEspera.fecha_fin_espera > dias[i],
                    PeriodoEspera.fecha_fin_espera <= dias[i + 1],
                )
            )

            if medico_id is not None:
                query = query.filter(MedicoPeriodoEspera.medico_id == medico_id)

            periodos.append(
                {
                    "fecha_inicio": dias[i],
                    "fecha_fin": dias[i + 1],
                    "cirugias": query.count(),
                    "cirugias_primed": query.filter(
                        PeriodoEspera.posicion_lista <= 10
                    ).count(),
                }
            )

        return {
            "periodos": periodos,
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
        }

    #### 7. % de reducción de pacientes sobre Tmax al usar modelo vs FIFO ####
    def reducion_sobre_tmax(self, anio: int, medico_id: Optional[int] = None):
        fecha_inicial, fecha_final = date(anio, 1, 1), date(anio, 12, 31)
        query_inicial = self.db.query(PeriodoEspera).filter(
            PeriodoEspera.ingreso_score != None
        )

        # Filtrar por tiempo
        query = query_inicial.filter(PeriodoEspera.fecha_fin_espera >= fecha_inicial)
        query = query.filter(PeriodoEspera.fecha_fin_espera <= fecha_final)

        if self.user is not None and self.user.rol == ROLES.MEDICO:
            query = query.join(PeriodoEspera.medico_periodos).filter(
                MedicoPeriodoEspera.medico_id == self.user.id
            )

        if medico_id is not None:
            query = query.join(PeriodoEspera.medico_periodos).filter(
                MedicoPeriodoEspera.medico_id == medico_id
            )

        numero_pacientes = query.count()

        data = query_inicial.filter(PeriodoEspera.fecha_inicio_espera <= date.today())
        data = data.order_by(asc(PeriodoEspera.fecha_inicio_espera)).all()

        primed_antes_tmax = 0
        no_primed_antes_tmax = 0
        for periodo in query.all():
            m_info = (
                self.db.query(InformacionMedica)
                .filter(InformacionMedica.periodo_espera_id == periodo.id)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .first()
            )

            if m_info.plazo_maximo_cirugia >= periodo.fecha_fin_espera.date():
                primed_antes_tmax += 1

            fifo = self.pocision_fifo(periodo)
            if fifo is None:
                continue

            fecha_fifo = self.obtener_fecha_fifo(fifo, anio)
            if fecha_fifo is None:
                continue

            if fecha_fifo <= periodo.fecha_fin_espera.date():
                no_primed_antes_tmax += 1
                
        return {
            "total": numero_pacientes,
            "primed": primed_antes_tmax,
            "fifo": no_primed_antes_tmax,
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
        }

    def pocision_fifo(self, periodo: PeriodoEspera):
        query = (
            self.db.query(PeriodoEspera)
            .order_by(asc(PeriodoEspera.fecha_inicio_espera))
            .all()
        )
        return query.index(periodo)

    def obtener_fecha_fifo(self, posicion: int, anio: int):
        query = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.fecha_fin_espera <= date(anio, 12, 31))
            .order_by(asc(PeriodoEspera.fecha_inicio_espera))
            .all()
        )
        if posicion >= len(query):
            return None
        return query[posicion].fecha_fin_espera.date()

    #### 8. % de círugias suspendidas que fueron planificadas mediante sistema PRIMED ####
    def cirugias_suspendidas_primed(self, mes: int, anio: int, medico_id: int = None):
        query = self.db.query(Cirugia)

        if medico_id is not None:
            query = query.join(Cirugia.periodo_espera)
            query = query.join(PeriodoEspera.medico_periodos)
            query = query.filter(MedicoPeriodoEspera.medico_id == medico_id)

        if self.user is not None and self.user.rol == ROLES.MEDICO:
            query = query.join(Cirugia.periodo_espera)
            query = query.join(PeriodoEspera.medico_periodos)
            query = query.filter(MedicoPeriodoEspera.medico_id == self.user.id)

        query = query.filter(
            cast(Cirugia.fecha_salida, Date)
            <= date(anio, mes, calendar.monthrange(anio, mes)[1])
        )
        query = query.filter(cast(Cirugia.fecha_salida, Date) >= date(anio, mes, 1))
        totales = query.count()
        query = query.filter(Cirugia.observaciones != "Atención")
        query = query.filter(Cirugia.fecha_programada != None)
        return {
            "total": totales,
            "suspendidas": query.count(),
            "medicos": UsuarioService(self.db, self.user).get_medicos_labels(),
        }
