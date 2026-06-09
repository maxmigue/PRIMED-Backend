# File: models.py
# Consolidated on 2025-06-01

from sqlalchemy import (
    Column, Integer, SmallInteger, String, DateTime, Boolean, ForeignKey, Float, Text, Date
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base


# -------------------------
# MODELO: Usuario
# -------------------------
class Usuario(Base):
    __tablename__ = "Usuario"
    
    id = Column(Integer, primary_key=True, index=True)
    activo = Column(Boolean, nullable=False, default=True)
    nombre = Column(String(100), nullable=False)
    rut = Column(String(12), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    telefono = Column(String(20), nullable=True)
    rol = Column(SmallInteger, nullable=False)  
    password = Column(String(255), nullable=False)
    registro = Column(DateTime, default=func.now())
    ultimo_acceso = Column(DateTime, nullable=True, default=func.now())
    
    medico_periodos = relationship("MedicoPeriodoEspera", back_populates="medico")


# -------------------------
# MODELO: Paciente
# -------------------------
class Paciente(Base):
    __tablename__ = "Paciente"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, nullable=False)
    edad = Column(Integer, nullable=True)
    ficha_clinica = Column(String, nullable=True)
    rut = Column(String, unique=True, nullable=False)
    telefono = Column(String, nullable=True)
    genero = Column(String, nullable=True)
    fecha_registro = Column(DateTime, default=func.now())
    
    periodo_espera = relationship("PeriodoEspera", back_populates="paciente")


# -------------------------
# MODELO: PeriodoEspera
# -------------------------
class PeriodoEspera(Base):
    __tablename__ = "Periodo_Espera"
    
    id = Column(Integer, primary_key=True, index=True)
    paciente_id = Column(Integer, ForeignKey("Paciente.id"))
    posicion_lista = Column(Integer, nullable=True)
    active = Column(Boolean, nullable=False, default=False)
    ingreso_score = Column(Float, nullable=True)
    fecha_inicio_espera = Column(DateTime, default=func.now())
    fecha_fin_espera = Column(DateTime, nullable=True)
    detalle = Column(Text, nullable=True)
    causal = Column(String, nullable=True)
    fecha_salida = Column(DateTime, nullable=True)
    
    paciente = relationship("Paciente", back_populates="periodo_espera")
    detalle_diagnostico = relationship("DetalleDiagnostico", back_populates="periodo_espera")
    informacion_medica = relationship("InformacionMedica", back_populates="periodo_espera")
    informacion_psicosocial = relationship("InformacionPsicosocial", back_populates="periodo_espera")
    detalle_patologia = relationship("DetallePacientePatologia", back_populates="periodo_espera")
    cirugias = relationship("Cirugia", back_populates="periodo_espera")
    medico_periodos = relationship("MedicoPeriodoEspera", back_populates="periodo_espera")
    

# -------------------------
# MODELO: MedicoPeriodoEspera
# -------------------------
class MedicoPeriodoEspera(Base):
    __tablename__ = "Medico_Periodo_Espera"
    
    id = Column(Integer, primary_key=True, index=True)
    periodo_espera_id = Column(Integer, ForeignKey("Periodo_Espera.id"))
    medico_id = Column(Integer, ForeignKey("Usuario.id"))
    fecha_asignacion = Column(DateTime, default=func.now())
    activo = Column(Boolean, nullable=True, default=True)
    
    medico = relationship("Usuario", back_populates="medico_periodos")
    periodo_espera = relationship("PeriodoEspera", back_populates="medico_periodos")

# -------------------------
# MODELO: Diagnostico
# -------------------------
class Diagnostico(Base):
    __tablename__ = "Diagnostico"
    
    id = Column(Integer, primary_key=True, index=True)
    codigo = Column(String, nullable=True)
    nombre = Column(String, nullable=False)
    peso = Column(Float, nullable=False)
    
    tipos_cirugia = relationship("DiagnosticoTipoCirugia", back_populates="diagnostico", cascade="all, delete-orphan")
    detalle_diagnostico = relationship("DetalleDiagnostico", back_populates="diagnostico")


class TipoCirucia(Base):
    __tablename__ = "Tipo_Cirugia"
    
    id = Column(Integer, primary_key=True, index=True)
    codigo = Column(String, nullable=True)
    nombre = Column(String, nullable=True)
    
    diagnosticos = relationship("DiagnosticoTipoCirugia", back_populates="tipo_cirugia")


# -------------------------
# MODELO: DiagnosticoTipoCirugia (Tabla Intermedia)
# -------------------------
class DiagnosticoTipoCirugia(Base):
    __tablename__ = "Diagnostico_Tipo_Cirugia"
    
    id = Column(Integer, primary_key=True, index=True)
    diagnostico_id = Column(Integer, ForeignKey("Diagnostico.id", ondelete="CASCADE"), nullable=False)
    tipo_cirugia_id = Column(Integer, ForeignKey("Tipo_Cirugia.id"), nullable=False)
    
    diagnostico = relationship("Diagnostico", back_populates="tipos_cirugia")
    tipo_cirugia = relationship("TipoCirucia", back_populates="diagnosticos")


# -------------------------
# MODELO: DetalleDiagnostico
# -------------------------
class DetalleDiagnostico(Base):
    __tablename__ = "Detalle_Diagnostico"
    
    id = Column(Integer, primary_key=True, index=True)
    diagnostico_id = Column(Integer, ForeignKey("Diagnostico.id"), nullable=True)
    periodo_espera_id = Column(Integer, ForeignKey("Periodo_Espera.id"))
    fecha_creacion = Column(DateTime, default=func.now())
    
    diagnostico = relationship("Diagnostico", back_populates="detalle_diagnostico")
    periodo_espera = relationship("PeriodoEspera", back_populates="detalle_diagnostico")


# -------------------------
# MODELO: InformacionMedica
# -------------------------
class InformacionMedica(Base):
    __tablename__ = "Informacion_Medica"
    
    id = Column(Integer, primary_key=True, index=True)
    periodo_espera_id = Column(Integer, ForeignKey("Periodo_Espera.id"))
    fecha_creacion = Column(DateTime, default=func.now())
    equipo_especial = Column(String, nullable=True)
    insumo_especial = Column(String, nullable=True)
    cirugia_larga = Column(Boolean, nullable=False)
    cama_cuidado_critico = Column(Boolean, nullable=False)
    trastorno_sueno = Column(Integer, nullable=False)
    dolor_eva = Column(Integer, nullable=False)
    otras_limitaciones = Column(Integer, nullable=True)
    hallazgos_anormales = Column(Integer, nullable=True)
    progresion_severidad = Column(Integer, nullable=True)
    mejora_cirugia = Column(Integer, nullable=True)
    desarrollo_comorbilidades = Column(Integer, nullable=True)
    urgencia_relativa = Column(Integer, nullable=True)
    plazo_maximo_cirugia = Column(Date, nullable=True)
    
    periodo_espera = relationship("PeriodoEspera", back_populates="informacion_medica")


# -------------------------
# MODELO: InformacionPsicosocial
# -------------------------
class InformacionPsicosocial(Base):
    __tablename__ = "Informacion_Psicosocial"
    
    id = Column(Integer, primary_key=True, index=True)
    periodo_espera_id = Column(Integer, ForeignKey("Periodo_Espera.id"))
    fecha_creacion = Column(DateTime, default=func.now())
    disminucion_habilidad_estudiar = Column(Integer, nullable=False)
    disminucion_habilidad_trabajar = Column(Integer, nullable=False)
    disminucion_actividad_domestica = Column(Integer, nullable=False)
    necesita_cuidador = Column(Integer, nullable=False)
    responsable_cuidado = Column(Integer, nullable=False)
    dificultad_traslado = Column(Integer, nullable=False)
    residencia = Column(Integer, nullable=False)
    
    periodo_espera = relationship("PeriodoEspera", back_populates="informacion_psicosocial")


# -------------------------
# MODELO: Cirugia
# -------------------------
class Cirugia(Base):
    __tablename__ = "Cirugia"
    
    id = Column(Integer, primary_key=True, index=True)
    periodo_id = Column(Integer, ForeignKey("Periodo_Espera.id"))
    fecha_programada = Column(DateTime, nullable=True)
    estado_cirugia = Column(String, nullable=False)
    
    periodo_espera = relationship("PeriodoEspera", back_populates="cirugias")


# -------------------------
# MODELO: Patologia
# -------------------------
class Patologia(Base):
    __tablename__ = "Patologia"
    
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, nullable=False)
    
    detalle_patologia = relationship("DetallePacientePatologia", back_populates="patologia")


# -------------------------
# MODELO: DetallePacientePatologia
# -------------------------
class DetallePacientePatologia(Base):
    __tablename__ = "Detalle_Paciente_Patologia"
    
    id = Column(Integer, primary_key=True, index=True)
    periodo_espera_id = Column(Integer, ForeignKey("Periodo_Espera.id"))
    patologia_id = Column(Integer, ForeignKey("Patologia.id"))
    detalle = Column(String, nullable=False)
    
    patologia = relationship("Patologia", back_populates="detalle_patologia")
    periodo_espera = relationship("PeriodoEspera", back_populates="detalle_patologia")
    

# -------------------------
# MODELO: CausalesEliminacion
# -------------------------
class CausalesEliminacion(Base):
    __tablename__ = "Causales_Eliminacion"
    
    id = Column(Integer, primary_key=True, index=True)    
    numero = Column(Integer, nullable=False)             # Número oficial de la causal (ej. 15)
    nombre = Column(String, nullable=False)              # Nombre breve o título
    activo = Column(Boolean, default=True)               # Si está habilitada para uso actual
    

