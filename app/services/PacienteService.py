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

    # --- GESTIÓN DE MÚLTIPLES PERIODOS ---
    
    def obtener_patologias_historicas_paciente(self, paciente_id: int):
        """Obtiene todas las patologías únicas que el paciente ha tenido en todos sus periodos"""
        patologias = (
            self.db.query(DetallePacientePatologia.patologia_id, Patologia.nombre)
            .join(PeriodoEspera, DetallePacientePatologia.periodo_espera_id == PeriodoEspera.id)
            .join(Patologia, DetallePacientePatologia.patologia_id == Patologia.id)
            .filter(PeriodoEspera.paciente_id == paciente_id)
            .distinct()
            .all()
        )
        
        return [
            {"id": patologia_id, "nombre": nombre}
            for patologia_id, nombre in patologias
        ]
    
    def listar_periodos_paciente(self, paciente_id: int):
        """Lista todos los periodos de espera de un paciente (activos e inactivos)"""
        paciente = self.db.query(Paciente).filter(Paciente.id == paciente_id).first()
        if not paciente:
            return None
        
        periodos = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.paciente_id == paciente_id)
            .order_by(desc(PeriodoEspera.fecha_inicio_espera), desc(PeriodoEspera.id))
            .all()
        )
        
        return [
            {
                "id": pe.id,
                "paciente_id": pe.paciente_id,
                "posicion_lista": pe.posicion_lista,
                "active": pe.active,
                "ingreso_score": pe.ingreso_score,
                "fecha_inicio_espera": pe.fecha_inicio_espera,
                "fecha_fin_espera": pe.fecha_fin_espera,
                "detalle": pe.detalle,
                "causal": pe.causal,
                "fecha_salida": pe.fecha_salida,
            }
            for pe in periodos
        ]

    def obtener_periodo_activo(self, paciente_id: int):
        """Obtiene el periodo de espera activo de un paciente"""
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera), desc(PeriodoEspera.id))
            .first()
        )
        
        if not periodo:
            return None
        
        return {
            "id": periodo.id,
            "paciente_id": periodo.paciente_id,
            "posicion_lista": periodo.posicion_lista,
            "active": periodo.active,
            "ingreso_score": periodo.ingreso_score,
            "fecha_inicio_espera": periodo.fecha_inicio_espera,
            "fecha_fin_espera": periodo.fecha_fin_espera,
            "detalle": periodo.detalle,
            "causal": periodo.causal,
            "fecha_salida": periodo.fecha_salida,
        }

    def obtener_periodos_activos(self, paciente_id: int):
        """Obtiene TODOS los periodos de espera activos de un paciente"""
        paciente = self.db.query(Paciente).filter(Paciente.id == paciente_id).first()
        if not paciente:
            return None
        
        periodos = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .order_by(desc(PeriodoEspera.fecha_inicio_espera), desc(PeriodoEspera.id))
            .all()
        )
        
        resultado = []
        for pe in periodos:
            # Verificar si tiene información médica
            tiene_info_medica = (
                self.db.query(InformacionMedica)
                .filter(InformacionMedica.periodo_espera_id == pe.id)
                .first()
            ) is not None
            
            # Verificar si tiene información psicosocial
            tiene_info_psicosocial = (
                self.db.query(InformacionPsicosocial)
                .filter(InformacionPsicosocial.periodo_espera_id == pe.id)
                .first()
            ) is not None
            
            # Verificar si tiene diagnósticos
            tiene_diagnosticos = (
                self.db.query(DetalleDiagnostico)
                .filter(DetalleDiagnostico.periodo_espera_id == pe.id)
                .count()
            ) > 0
            
            # Verificar si la información médica tiene plazo_maximo_cirugia
            info_medica = (
                self.db.query(InformacionMedica)
                .filter(InformacionMedica.periodo_espera_id == pe.id)
                .order_by(desc(InformacionMedica.fecha_creacion))
                .first()
            )
            tiene_plazo_maximo = info_medica and info_medica.plazo_maximo_cirugia is not None
            
            # Obtener diagnósticos del periodo
            detalles_diagnosticos = (
                self.db.query(DetalleDiagnostico)
                .filter(DetalleDiagnostico.periodo_espera_id == pe.id)
                .all()
            )
            
            nombres_diagnosticos = [
                detalle.diagnostico.nombre 
                for detalle in detalles_diagnosticos 
                if detalle.diagnostico
            ]
            
            resultado.append({
                "id": pe.id,
                "paciente_id": pe.paciente_id,
                "posicion_lista": pe.posicion_lista,
                "active": pe.active,
                "ingreso_score": pe.ingreso_score,
                "fecha_inicio_espera": pe.fecha_inicio_espera,
                "fecha_fin_espera": pe.fecha_fin_espera,
                "detalle": pe.detalle,
                "causal": pe.causal,
                "fecha_salida": pe.fecha_salida,
                "tiene_info_medica": tiene_info_medica and tiene_plazo_maximo,
                "tiene_info_psicosocial": tiene_info_psicosocial,
                "tiene_diagnosticos": tiene_diagnosticos,
                "diagnosticos": nombres_diagnosticos,  # 👈 Nuevo campo
            })
        
        return resultado

    def crear_nuevo_periodo(self, paciente_id: int, periodo_data):
        """Crea un nuevo periodo de espera para un paciente existente.
        Si las patologías son nuevas, las agrega a todos los periodos activos del paciente."""
        paciente = self.db.query(Paciente).filter(Paciente.id == paciente_id).first()
        if not paciente:
            return None
        
        # Obtener patologías históricas del paciente (de todos sus periodos)
        patologias_historicas = set(
            self.db.query(DetallePacientePatologia.patologia_id)
            .join(PeriodoEspera, DetallePacientePatologia.periodo_espera_id == PeriodoEspera.id)
            .filter(PeriodoEspera.paciente_id == paciente_id)
            .distinct()
            .all()
        )
        patologias_historicas = {pid for (pid,) in patologias_historicas}
        
        # Identificar patologías nuevas
        patologias_nuevas = []
        if periodo_data.patologias:
            patologias_nuevas = [
                pid for pid in periodo_data.patologias 
                if pid not in patologias_historicas
            ]
        
        # Crear nuevo periodo
        fecha_inicio = periodo_data.fecha_inicio_espera or datetime.now()
        nuevo_periodo = PeriodoEspera(
            paciente_id=paciente_id,
            fecha_inicio_espera=fecha_inicio,
            active=True,
            detalle=periodo_data.detalle,
        )
        self.db.add(nuevo_periodo)
        self.db.flush()
        
        print(f"✨ Creando nuevo periodo {nuevo_periodo.id} para paciente {paciente_id}")
        
        # 🔹 IMPORTANTE: Guardar diagnósticos si vienen en el periodo_data
        if hasattr(periodo_data, 'diagnosticos') and periodo_data.diagnosticos:
            print(f"📋 Guardando {len(periodo_data.diagnosticos)} diagnóstico(s)")
            for diagnostico_id in periodo_data.diagnosticos:
                detalle_diagnostico = DetalleDiagnostico(
                    periodo_espera_id=nuevo_periodo.id,
                    diagnostico_id=diagnostico_id,
                )
                self.db.add(detalle_diagnostico)
                print(f"  ✅ Diagnóstico ID {diagnostico_id} agregado")
        else:
            print(f"⚠️ No se recibieron diagnósticos en periodo_data")
        
        # Asignar médico tratante si viene
        if hasattr(periodo_data, 'medico_tratante') and periodo_data.medico_tratante:
            mpe = MedicoPeriodoEspera(
                periodo_espera_id=nuevo_periodo.id,
                medico_id=periodo_data.medico_tratante,
                activo=True,
            )
            self.db.add(mpe)
        
        # Asignar patologías al nuevo periodo
        if hasattr(periodo_data, 'patologias') and periodo_data.patologias:
            for patologia_id in periodo_data.patologias:
                self.db.add(
                    DetallePacientePatologia(
                        periodo_espera_id=nuevo_periodo.id,
                        patologia_id=patologia_id,
                        detalle="Diagnóstico confirmado",
                    )
                )
        
        # Crear información médica si viene incluida
        if hasattr(periodo_data, 'informacion_medica') and periodo_data.informacion_medica:
            info_med = periodo_data.informacion_medica
            nueva_info_medica = InformacionMedica(
                periodo_espera_id=nuevo_periodo.id,
                fecha_creacion=datetime.now(timezone.utc),
                cirugia_larga=info_med.get('cirugia_larga', False),
                cama_cuidado_critico=info_med.get('cama_cuidado_critico', False),
                trastorno_sueno=info_med.get('trastorno_sueno', 0),
                dolor_eva=info_med.get('dolor_eva', 0),
                otras_limitaciones=info_med.get('otras_limitaciones', 0),
                hallazgos_anormales=info_med.get('hallazgos_anormales', 0),
                progresion_severidad=info_med.get('progresion_severidad', 0),
                mejora_cirugia=info_med.get('mejora_cirugia', 0),
                desarrollo_comorbilidades=info_med.get('desarrollo_comorbilidades', 0),
                urgencia_relativa=info_med.get('urgencia_relativa', 0),
                equipo_especial=info_med.get('equipo_especial', 'No'),
                insumo_especial=info_med.get('insumo_especial', 'No'),
                plazo_maximo_cirugia=info_med.get('plazo_maximo_cirugia'),
            )
            self.db.add(nueva_info_medica)
            print(f"  ✅ Información médica creada")
        
        # 🔹 Crear información psicosocial si viene incluida
        if hasattr(periodo_data, 'informacion_psicosocial') and periodo_data.informacion_psicosocial:
            info_psico = periodo_data.informacion_psicosocial
            nueva_info_psico = InformacionPsicosocial(
                periodo_espera_id=nuevo_periodo.id,
                fecha_creacion=datetime.now(timezone.utc),
                disminucion_habilidad_estudiar=info_psico.get('disminucion_habilidad_estudiar', 0),
                disminucion_habilidad_trabajar=info_psico.get('disminucion_habilidad_trabajar', 0),
                disminucion_actividad_domestica=info_psico.get('disminucion_actividad_domestica', 0),
                necesita_cuidador=info_psico.get('necesita_cuidador', 1),
                responsable_cuidado=info_psico.get('responsable_cuidado', 1),
                dificultad_traslado=info_psico.get('dificultad_traslado', 1),
                residencia=info_psico.get('residencia', 0),
            )
            self.db.add(nueva_info_psico)
            print(f"  ✅ Información psicosocial creada desde formulario")
        else:
            # Si no viene info psicosocial en el formulario, copiar la existente del paciente
            info_psico_existente = (
                self.db.query(InformacionPsicosocial)
                .join(PeriodoEspera, InformacionPsicosocial.periodo_espera_id == PeriodoEspera.id)
                .filter(PeriodoEspera.paciente_id == paciente_id)
                .order_by(desc(InformacionPsicosocial.fecha_creacion))
                .first()
            )
            
            if info_psico_existente:
                nueva_info_psico = InformacionPsicosocial(
                    periodo_espera_id=nuevo_periodo.id,
                    fecha_creacion=datetime.now(timezone.utc),
                    disminucion_habilidad_estudiar=info_psico_existente.disminucion_habilidad_estudiar,
                    disminucion_habilidad_trabajar=info_psico_existente.disminucion_habilidad_trabajar,
                    disminucion_actividad_domestica=info_psico_existente.disminucion_actividad_domestica,
                    necesita_cuidador=info_psico_existente.necesita_cuidador,
                    responsable_cuidado=info_psico_existente.responsable_cuidado,
                    dificultad_traslado=info_psico_existente.dificultad_traslado,
                    residencia=info_psico_existente.residencia,
                )
                self.db.add(nueva_info_psico)
                print(f"  ✅ Información psicosocial copiada desde periodo anterior")
        
        # Si hay patologías nuevas, propagarlas a TODOS los otros periodos activos
        if patologias_nuevas:
            otros_periodos_activos = (
                self.db.query(PeriodoEspera)
                .filter(
                    PeriodoEspera.paciente_id == paciente_id,
                    PeriodoEspera.active.is_(True),
                    PeriodoEspera.id != nuevo_periodo.id  # Excluir el periodo recién creado
                )
                .all()
            )
            
            for periodo in otros_periodos_activos:
                # Obtener patologías actuales del periodo
                patologias_periodo = set(
                    pid for (pid,) in self.db.query(DetallePacientePatologia.patologia_id)
                    .filter(DetallePacientePatologia.periodo_espera_id == periodo.id)
                    .all()
                )
                
                # Agregar solo las patologías que no tiene este periodo
                for patologia_id in patologias_nuevas:
                    if patologia_id not in patologias_periodo:
                        self.db.add(
                            DetallePacientePatologia(
                                periodo_espera_id=periodo.id,
                                patologia_id=patologia_id,
                                detalle="Actualizado desde nuevo periodo",
                            )
                        )
        
        self.db.commit()
        self.db.refresh(nuevo_periodo)
        
        print(f"✅ Periodo {nuevo_periodo.id} creado exitosamente")
        
        return {
            "id": nuevo_periodo.id,
            "paciente_id": nuevo_periodo.paciente_id,
            "posicion_lista": nuevo_periodo.posicion_lista,
            "active": nuevo_periodo.active,
            "ingreso_score": nuevo_periodo.ingreso_score,
            "fecha_inicio_espera": nuevo_periodo.fecha_inicio_espera,
            "fecha_fin_espera": nuevo_periodo.fecha_fin_espera,
            "detalle": nuevo_periodo.detalle,
            "causal": nuevo_periodo.causal,
            "fecha_salida": nuevo_periodo.fecha_salida,
            "patologias_nuevas_agregadas": patologias_nuevas,
            "periodos_actualizados": len(otros_periodos_activos) if patologias_nuevas else 0,
        }

    def cerrar_periodo(self, periodo_id: int, cierre_data):
        """Cierra un periodo de espera específico"""
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if not periodo:
            return None
        
        # Actualizar periodo
        periodo.active = False
        periodo.causal = cierre_data.causal
        periodo.detalle = cierre_data.detalle or periodo.detalle
        periodo.fecha_fin_espera = cierre_data.fecha_fin_espera or datetime.now(timezone.utc)
        periodo.fecha_salida = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(periodo)
        
        return {
            "id": periodo.id,
            "paciente_id": periodo.paciente_id,
            "posicion_lista": periodo.posicion_lista,
            "active": periodo.active,
            "ingreso_score": periodo.ingreso_score,
            "fecha_inicio_espera": periodo.fecha_inicio_espera,
            "fecha_fin_espera": periodo.fecha_fin_espera,
            "detalle": periodo.detalle,
            "causal": periodo.causal,
            "fecha_salida": periodo.fecha_salida,
        }

    def obtener_info_medica_por_periodo(self, periodo_id: int):
        """Obtiene toda la información médica de un periodo específico"""
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if not periodo:
            return None
        
        info_medica = (
            self.db.query(InformacionMedica)
            .filter(InformacionMedica.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionMedica.fecha_creacion))
            .all()
        )
        
        return [
            {
                "id": im.id,
                "periodo_espera_id": im.periodo_espera_id,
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
            for im in info_medica
        ]

    def obtener_info_psicosocial_por_periodo(self, periodo_id: int):
        """Obtiene toda la información psicosocial de un periodo específico"""
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if not periodo:
            return None
        
        info_psicosocial = (
            self.db.query(InformacionPsicosocial)
            .filter(InformacionPsicosocial.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionPsicosocial.fecha_creacion))
            .all()
        )
        
        return [
            {
                "id": ip.id,
                "periodo_espera_id": ip.periodo_espera_id,
                "fecha_creacion": ip.fecha_creacion,
                "disminucion_habilidad_estudiar": ip.disminucion_habilidad_estudiar,
                "disminucion_habilidad_trabajar": ip.disminucion_habilidad_trabajar,
                "disminucion_actividad_domestica": ip.disminucion_actividad_domestica,
                "necesita_cuidador": ip.necesita_cuidador,
                "responsable_cuidado": ip.responsable_cuidado,
                "dificultad_traslado": ip.dificultad_traslado,
                "residencia": ip.residencia,
            }
            for ip in info_psicosocial
        ]


    def actualizar_info_medica_por_periodo(self, periodo_id: int, info_medica: dict):
        """Actualiza la información médica más reciente de un periodo específico"""
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        if not periodo:
            return None
        
        # Buscar la información médica más reciente del periodo
        info_medica_actual = (
            self.db.query(InformacionMedica)
            .filter(InformacionMedica.periodo_espera_id == periodo_id)
            .order_by(desc(InformacionMedica.fecha_creacion))
            .first()
        )
        
        # Si no existe información médica, crear una nueva con valores por defecto
        if not info_medica_actual:
            info_medica_actual = InformacionMedica(
                periodo_espera_id=periodo_id,
                fecha_creacion=datetime.now(timezone.utc),
                # Inicializar campos obligatorios con valores por defecto
                cirugia_larga=info_medica.get('cirugia_larga', False),
                cama_cuidado_critico=info_medica.get('cama_cuidado_critico', False),
                trastorno_sueno=info_medica.get('trastorno_sueno', 0),
                dolor_eva=info_medica.get('dolor_eva', 0),
                otras_limitaciones=info_medica.get('otras_limitaciones', 0),
                hallazgos_anormales=info_medica.get('hallazgos_anormales', 0),
                progresion_severidad=info_medica.get('progresion_severidad', 0),
                mejora_cirugia=info_medica.get('mejora_cirugia', 0),
                desarrollo_comorbilidades=info_medica.get('desarrollo_comorbilidades', 0),
                urgencia_relativa=info_medica.get('urgencia_relativa', 0),
                equipo_especial=info_medica.get('equipo_especial', 'No'),
                insumo_especial=info_medica.get('insumo_especial', 'No'),
                plazo_maximo_cirugia=info_medica.get('plazo_maximo_cirugia'),
            )
            self.db.add(info_medica_actual)
        else:
            # Actualizar los campos médicos existentes
            campos_permitidos = [
                'equipo_especial', 'insumo_especial', 'cirugia_larga', 
                'cama_cuidado_critico', 'trastorno_sueno', 'dolor_eva',
                'otras_limitaciones', 'hallazgos_anormales', 'progresion_severidad',
                'mejora_cirugia', 'desarrollo_comorbilidades', 'urgencia_relativa',
                'plazo_maximo_cirugia'
            ]
            
            for key, value in info_medica.items():
                if key in campos_permitidos and hasattr(info_medica_actual, key):
                    setattr(info_medica_actual, key, value)
        
        self.db.commit()
        self.db.refresh(info_medica_actual)
        
        return {
            "id": info_medica_actual.id,
            "periodo_espera_id": info_medica_actual.periodo_espera_id,
            "fecha_creacion": info_medica_actual.fecha_creacion,
            "equipo_especial": info_medica_actual.equipo_especial,
            "insumo_especial": info_medica_actual.insumo_especial,
            "cirugia_larga": info_medica_actual.cirugia_larga,
            "cama_cuidado_critico": info_medica_actual.cama_cuidado_critico,
            "trastorno_sueno": info_medica_actual.trastorno_sueno,
            "dolor_eva": info_medica_actual.dolor_eva,
            "otras_limitaciones": info_medica_actual.otras_limitaciones,
            "hallazgos_anormales": info_medica_actual.hallazgos_anormales,
            "progresion_severidad": info_medica_actual.progresion_severidad,
            "mejora_cirugia": info_medica_actual.mejora_cirugia,
            "desarrollo_comorbilidades": info_medica_actual.desarrollo_comorbilidades,
            "urgencia_relativa": info_medica_actual.urgencia_relativa,
            "plazo_maximo_cirugia": info_medica_actual.plazo_maximo_cirugia,
        }

    def actualizar_info_psicosocial_paciente(self, paciente_id: int, info_psicosocial: dict):
        """Actualiza la información psicosocial en TODOS los periodos activos del paciente"""
        paciente = self.db.query(Paciente).filter(Paciente.id == paciente_id).first()
        if not paciente:
            return None
        
        # Obtener todos los periodos activos del paciente
        periodos_activos = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id,
                PeriodoEspera.active.is_(True),
            )
            .all()
        )
        
        print(f"🔍 Paciente {paciente_id}: {len(periodos_activos)} periodo(s) activo(s) encontrado(s)")
        
        if not periodos_activos:
            print(f"⚠️ No hay periodos activos para el paciente {paciente_id}")
            return {"message": "No hay periodos activos para actualizar", "periodos_actualizados": []}
        
        campos_permitidos = [
            'disminucion_habilidad_estudiar', 'disminucion_habilidad_trabajar',
            'disminucion_actividad_domestica', 'necesita_cuidador', 
            'responsable_cuidado', 'dificultad_traslado', 'residencia'
        ]
        
        periodos_actualizados = []
        
        # Actualizar o crear información psicosocial en cada periodo activo
        for periodo in periodos_activos:
            print(f"📝 Procesando periodo {periodo.id}")
            
            # Buscar la información psicosocial más reciente del periodo
            info_psico_actual = (
                self.db.query(InformacionPsicosocial)
                .filter(InformacionPsicosocial.periodo_espera_id == periodo.id)
                .order_by(desc(InformacionPsicosocial.fecha_creacion))
                .first()
            )
            
            # Si no existe, crear una nueva CON LOS VALORES
            if not info_psico_actual:
                print(f"✨ Creando nueva información psicosocial para periodo {periodo.id}")
                info_psico_actual = InformacionPsicosocial(
                    periodo_espera_id=periodo.id,
                    fecha_creacion=datetime.now(timezone.utc),
                    # ⚠️ IMPORTANTE: Inicializar con los valores recibidos
                    disminucion_habilidad_estudiar=info_psicosocial.get('disminucion_habilidad_estudiar', 0),
                    disminucion_habilidad_trabajar=info_psicosocial.get('disminucion_habilidad_trabajar', 0),
                    disminucion_actividad_domestica=info_psicosocial.get('disminucion_actividad_domestica', 0),
                    necesita_cuidador=info_psicosocial.get('necesita_cuidador', 1),
                    responsable_cuidado=info_psicosocial.get('responsable_cuidado', 1),
                    dificultad_traslado=info_psicosocial.get('dificultad_traslado', 1),
                    residencia=info_psicosocial.get('residencia', 0),
                )
                self.db.add(info_psico_actual)
                print(f"  📊 Valores iniciales:")
                for key in campos_permitidos:
                    print(f"    • {key}: {getattr(info_psico_actual, key)}")
            else:
                print(f"📝 Actualizando información psicosocial existente (ID: {info_psico_actual.id})")
                # Actualizar los campos psicosociales
                for key, value in info_psicosocial.items():
                    if key in campos_permitidos and hasattr(info_psico_actual, key):
                        old_value = getattr(info_psico_actual, key)
                        setattr(info_psico_actual, key, value)
                        print(f"  • {key}: {old_value} → {value}")
            
            periodos_actualizados.append({
                "periodo_id": periodo.id,
                "info_psicosocial_id": info_psico_actual.id if info_psico_actual.id else None,
            })
        
        self.db.commit()
        print(f"✅ Commit exitoso. {len(periodos_actualizados)} periodo(s) actualizado(s)")
        
        return {
            "paciente_id": paciente_id,
            "message": f"Información psicosocial actualizada en {len(periodos_actualizados)} periodo(s) activo(s)",
            "periodos_actualizados": periodos_actualizados,
        }