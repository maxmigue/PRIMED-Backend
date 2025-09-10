# File: app/services/PacienteService.py
# Created: 2025-05-29

from datetime import datetime, timezone, date
from typing import Optional

from sqlalchemy import desc, asc
from sqlalchemy.orm import Session, joinedload, selectinload
from app.models import (
    Paciente,
    PeriodoEspera,
    DetallePacientePatologia,
    MedicoPeriodoEspera,
    Usuario,
    DetalleDiagnostico,
    InformacionPsicosocial,
    InformacionMedica,
    Diagnostico,
    Patologia,
    Cirugia,
)
from app.schemas.paciente import PacientCreate


def _normalize_rut(rut: str) -> str:
    # Mantiene tu intención original de quitar ceros a la izquierda
    return (rut or "").lstrip("0").strip()


def _normalize_phone(phone: str) -> str:
    p = (phone or "").strip()
    return p if p.startswith("+") else f"+{p}" if p else p


class PacientService:
    def __init__(self, db: Session):
        self.db = db

    # --- CREATE ---
    def agregar_paciente(self, paciente: PacientCreate):
        rut_limpio = _normalize_rut(paciente.rut)
        

        # ¿Existe ya?
        existing = self.db.query(Paciente).filter_by(rut=rut_limpio).first()
        if existing:
            return existing
        
        new_pacient = Paciente(
            edad=paciente.edad,
            ficha_clinica=str(paciente.fichaClinica),
            nombre=paciente.nombre,
            rut=rut_limpio,
            telefono=_normalize_phone(paciente.telefono),
            genero=paciente.genero,
        )
        self.db.add(new_pacient)
        self.db.flush()  # genera new_pacient.id

        # Periodo en espera (activo)
        fecha_inicio = paciente.fecha_inicio_espera or datetime.now()
        new_periodo = PeriodoEspera(
            paciente_id=new_pacient.id,
            fecha_inicio_espera=fecha_inicio,
            active=True,
        )
        self.db.add(new_periodo)
        self.db.flush()  # genera new_periodo.id

        # Medico tratante (si viene), asignar por relación para no depender del id antes del flush
        if getattr(paciente, "medico_tratante", None):
            mpe = MedicoPeriodoEspera(
                medico_id=paciente.medico_tratante,
                periodo_espera=new_periodo,  # << relación, no FK manual
            )
            self.db.add(mpe)

        # Patologías del periodo
        for patologia_id in getattr(paciente, "patologias", []) or []:
            self.db.add(
                DetallePacientePatologia(
                    periodo_espera=new_periodo,
                    patologia_id=patologia_id,
                    detalle="Diagnóstico confirmado",
                )
            )

        self.db.commit()
        self.db.refresh(new_pacient)
        return new_pacient

    # --- READ ---
    def listar_pacientes(self):
        return self.db.query(Paciente).all()

    def get_general_info_by_id(self, paciente_id: int):
        # 1) Datos del paciente por su ID (no por PeriodoEspera)
        info = (
            self.db.query(
                Paciente.id,
                Paciente.rut,
                Paciente.nombre,
                Paciente.edad,
                Paciente.ficha_clinica,
                Paciente.genero,
                Paciente.telefono,
            )
            .filter(Paciente.id == paciente_id)   # <-- corregido
            .first()
        )
        if not info:
            return None

        # 2) Armar respuesta base (solo info del paciente)
        keys = [
            "id",
            "rut",
            "nombre",
            "edad",
            "ficha_clinica",
            "genero",
            "telefono",
            "posicion_lista",
        ]
        result = dict(zip(keys, list(info) + [None]))
        result["patologias"] = []
        result["medico_tratante"] = None

        # 3) Buscar periodo ACTIVO más reciente (si no hay, devolver solo lo base)
        periodo: Optional[PeriodoEspera] = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),               # o usa fecha_fin_espera.is_(None) si esa es tu regla
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera), desc(PeriodoEspera.id))
            .first()
        )
        if not periodo:
            return result

        # 4) Completar datos del periodo
        result["posicion_lista"] = getattr(periodo, "posicion_lista", None)

        # Patologías SOLO del periodo activo
        detalles = (
            self.db.query(DetallePacientePatologia.patologia_id)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo.id)
            .all()
        )
        result["patologias"] = [pid for (pid,) in detalles]

        # Médico tratante: el más reciente activo
        mpe = (
            self.db.query(MedicoPeriodoEspera)
            .filter(
                MedicoPeriodoEspera.periodo_espera_id == periodo.id,
                MedicoPeriodoEspera.activo.is_(True),
            )
            .order_by(desc(MedicoPeriodoEspera.fecha_asignacion), desc(MedicoPeriodoEspera.id))
            .first()
        )
        if mpe and mpe.medico:
            result["medico_tratante"] = mpe.medico.nombre

        return result

    def get_top_pacients(self):
        return (
            self.db.query(Paciente)
            .options(
                joinedload(Paciente.periodo_espera)
                .joinedload(PeriodoEspera.detalle_patologia)
                .joinedload(DetallePacientePatologia.patologia)
            )
            .join(Paciente.periodo_espera)
            .filter(
                PeriodoEspera.active.is_(True),
                PeriodoEspera.ingreso_score.is_not(None),
            )
            .order_by(PeriodoEspera.posicion_lista.asc())
            .limit(20)
            .all()
        )

    # --- UPDATE ---
    def actualizar_paciente(self, paciente_id: int, paciente: PacientCreate):
        existing = self.db.query(Paciente).filter(Paciente.id == paciente_id).first()
        if not existing:
            return None  # Mantengo la lógica de retorno “silencioso”; si prefieres 404, hazlo en el router.

        # Datos básicos (normalizados de forma consistente)
        existing.edad = paciente.edad
        existing.ficha_clinica = str(paciente.fichaClinica)
        existing.nombre = paciente.nombre
        existing.rut = _normalize_rut(paciente.rut)
        existing.telefono = _normalize_phone(paciente.telefono)
        existing.genero = paciente.genero

        # Periodo activo
        periodo_activo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .first()
        )
        if not periodo_activo:
            # Si no hay periodo activo, confirmo la misma semántica: no truena, actualiza datos básicos.
            self.db.commit()
            self.db.refresh(existing)
            return existing

        # Reset de patologías del periodo activo
        (
            self.db.query(DetallePacientePatologia)
            .filter(DetallePacientePatologia.periodo_espera_id == periodo_activo.id)
            .delete(synchronize_session=False)
        )

        # Nuevas patologías
        for patologia_id in getattr(paciente, "patologias", []) or []:
            self.db.add(
                DetallePacientePatologia(
                    periodo_espera_id=periodo_activo.id,
                    patologia_id=patologia_id,
                    detalle="Diagnóstico confirmado",
                )
            )

        self.db.commit()
        self.db.refresh(existing)
        return existing

    # --- ADMISIÓN ---
    def admision_date(self, paciente_id: int):
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera))
            .first()
        )
        return getattr(periodo, "fecha_inicio_espera", None)

    def update_admision_date(self, paciente_id: int, admision_date: date):
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera))
            .first()
        )
        if not periodo:
            return None

        periodo.fecha_inicio_espera = admision_date
        self.db.commit()
        self.db.refresh(periodo)
        return periodo

    def update_medico(self, paciente_id: int, medico_id: int):
        # 1) Paciente y médico (no lanzan excepción)
        paciente = (
            self.db.query(Paciente)
            .filter(Paciente.id == paciente_id)
            .first()
        )
        if not paciente:
            return None

        # 2) Período abierto más reciente
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.fecha_fin_espera.is_(None),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera), desc(PeriodoEspera.id))
            .first()
        )

        if not periodo:
            periodo = PeriodoEspera(
                paciente_id=paciente_id,
                active=True,  # si usas este flag
            )
            self.db.add(periodo)
            self.db.flush()  # asegura periodo.id

        # 3) Desactivar previos y crear nueva asignación
        (
            self.db.query(MedicoPeriodoEspera)
            .filter(
                MedicoPeriodoEspera.periodo_espera_id == periodo.id,
                MedicoPeriodoEspera.activo.is_(True),
            )
            .update({MedicoPeriodoEspera.activo: False}, synchronize_session=False)
        )

        self.db.add(
            MedicoPeriodoEspera(
                periodo_espera_id=periodo.id,
                medico_id=medico_id,
                activo=True,
            )
        )

        self.db.commit()
        self.db.refresh(periodo)
        return periodo
    
    
    def get_historial(self, paciente_id: int):
        paciente = self.db.query(Paciente).join(PeriodoEspera).join(MedicoPeriodoEspera)
        paciente = paciente.join(DetalleDiagnostico).join(InformacionPsicosocial).join(InformacionMedica)
        paciente = paciente.join(Diagnostico).join(Patologia).join(Cirugia).join(DetalleDiagnostico)
        paciente = paciente.join(DetallePacientePatologia).join(PeriodoEspera).join(Usuario)

        paciente = paciente.filter(Paciente.id == paciente_id).first()
        print(vars(paciente))

        return paciente

    def get_historial(self, paciente_id: int):
        # 1) Cargar paciente + TODO su grafo de periodos y relaciones
        paciente = (
            self.db.query(Paciente)
            .options(
                selectinload(Paciente.periodo_espera).options(
                    # Médicos asignados al período + datos del usuario
                    selectinload(PeriodoEspera.medico_periodos)
                        .joinedload(MedicoPeriodoEspera.medico),

                    # Diagnósticos del período + su diagnóstico base y tipo de cirugía
                    selectinload(PeriodoEspera.detalle_diagnostico)
                        .joinedload(DetalleDiagnostico.diagnostico)
                        .joinedload(Diagnostico.tipo_cirugia),  # ojo: tu clase es TipoCirucia (está bien referenciada)

                    # Info médica y psicosocial
                    selectinload(PeriodoEspera.informacion_medica),
                    selectinload(PeriodoEspera.informacion_psicosocial),

                    # Cirugías del período
                    selectinload(PeriodoEspera.cirugias),

                    # Patologías del período
                    selectinload(PeriodoEspera.detalle_patologia)
                        .joinedload(DetallePacientePatologia.patologia),
                )
            )
            .filter(Paciente.id == paciente_id)
            .first()
        )
        if not paciente:
            return None  # o 404 desde el endpoint

        # 2) Ordenar periodos (más recientes primero)
        periodos = sorted(
            paciente.periodo_espera,
            key=lambda pe: ((pe.fecha_inicio_espera or datetime.min), pe.id),
            reverse=True,
        )
        
        return {
            "paciente": {
                "id": paciente.id,
                "nombre": paciente.nombre,
                "rut": paciente.rut,
                "telefono": paciente.telefono,
                "genero": paciente.genero,
                "ficha_clinica": paciente.ficha_clinica,
                "edad": paciente.edad,
                "fecha_registro": paciente.fecha_registro,
            },
            "periodos": [self.serialize_periodo(pe) for pe in periodos],  # [] si no hay
        }

    def serialize_periodo(self, pe: PeriodoEspera):
        medicos = sorted(
            pe.medico_periodos,
            key=lambda m: ((m.fecha_asignacion or datetime.min), m.id),
            reverse=True,
        )
        return {
            "id": pe.id,
            "posicion_lista": pe.posicion_lista,
            "active": pe.active,
            "fecha_inicio_espera": pe.fecha_inicio_espera,
            "fecha_fin_espera": pe.fecha_fin_espera,
            "detalle": pe.detalle,
            "causal": pe.causal,
            "fecha_salida": pe.fecha_salida,

            "medicos": [
                {
                    "id": mp.id,
                    "medico_id": mp.medico_id,
                    "nombre": mp.medico.nombre if mp.medico else None,
                    "activo": mp.activo,
                    "fecha_asignacion": mp.fecha_asignacion,
                }
                for mp in medicos
            ],

            "diagnosticos": [
                {
                    "detalle_id": dd.id,
                    "diagnostico_id": dd.diagnostico_id,
                    "codigo": dd.diagnostico.codigo if dd.diagnostico else None,
                    "nombre": dd.diagnostico.nombre if dd.diagnostico else None,
                    "tipo_cirugia": (
                        dd.diagnostico.tipo_cirugia.nombre
                        if dd.diagnostico and dd.diagnostico.tipo_cirugia
                        else None
                    ),
                    "fecha_creacion": dd.fecha_creacion,
                }
                for dd in pe.detalle_diagnostico
            ],

            "informacion_medica": [
                {
                    "id": im.id,
                    "fecha_creacion": im.fecha_creacion,
                    "equipo_especial": im.equipo_especial,
                    "insumo_especial": im.insumo_especial,
                    "cirugia_larga": im.cirugia_larga,
                    "cama_cuidado_critico": im.cama_cuidado_critico,
                    "trastorno_sueno": im.trastorno_sueno,
                    "dolor_eva": im.dolor_eva,
                    "otras_limitaciones": im.otras_limitaciones,
                    "hallazgos_anormales": im.hallazgos_anormales,
                    "progresion_severidad": im.progresion_severidad,
                    "mejora_cirugia": im.mejora_cirugia,
                    "desarrollo_comorbilidades": im.desarrollo_comorbilidades,
                    "urgencia_relativa": im.urgencia_relativa,
                    "plazo_maximo_cirugia": im.plazo_maximo_cirugia,
                }
                for im in pe.informacion_medica
            ],

            "informacion_psicosocial": [
                {
                    "id": ip.id,
                    "fecha_creacion": ip.fecha_creacion,
                    "disminucion_habilidad_estudiar": ip.disminucion_habilidad_estudiar,
                    "disminucion_habilidad_trabajar": ip.disminucion_habilidad_trabajar,
                    "disminucion_actividad_domestica": ip.disminucion_actividad_domestica,
                    "necesita_cuidador": ip.necesita_cuidador,
                    "responsable_cuidado": ip.responsable_cuidado,
                    "dificultad_traslado": ip.dificultad_traslado,
                    "residencia": ip.residencia,
                }
                for ip in pe.informacion_psicosocial
            ],

            "cirugias": [
                {
                    "id": c.id,
                    "fecha_programada": c.fecha_programada,
                    "estado_cirugia": c.estado_cirugia,
                }
                for c in pe.cirugias
            ],

            "patologias": [
                {
                    "id": dpp.patologia_id,
                    "nombre": dpp.patologia.nombre if dpp.patologia else None,
                    "detalle": dpp.detalle,
                }
                for dpp in pe.detalle_patologia
            ],
        }