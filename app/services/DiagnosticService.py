# File: app\services\diagnosticService.py
# Created: 2025-06-17

from sqlalchemy import func, literal
from sqlalchemy.orm import Session, joinedload
from app.models import Diagnostico, DetalleDiagnostico, PeriodoEspera, DiagnosticoTipoCirugia
from app.schemas.diagnostic import UpdateDiagnosticoRequest, DiagnosticCreate


class DiagnosticService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_tipo_cirugia_by_diagnostico_id(self, diagnostico_id: int):
        """Obtiene los tipos de cirugía para un diagnóstico específico"""
        diagnostico = (
            self.db.query(Diagnostico)
            .options(joinedload(Diagnostico.tipos_cirugia).joinedload(DiagnosticoTipoCirugia.tipo_cirugia))
            .filter(Diagnostico.id == diagnostico_id)
            .first()
        )
        if not diagnostico or not diagnostico.tipos_cirugia:
            return []
        return [dt.tipo_cirugia for dt in diagnostico.tipos_cirugia if dt.tipo_cirugia]

    def agregar_diagnostico(self, diagnostico: DiagnosticCreate):
        nombre_normalizado = diagnostico.nombre.lower()

        existente = (
            self.db.query(Diagnostico)
            .filter(
                func.lower(Diagnostico.nombre) ==
                func.lower(literal(nombre_normalizado))
            )
            .first()
        )

        if existente:
            return existente
        
        diagnostico_nuevo = Diagnostico(
            nombre=diagnostico.nombre, 
            peso=diagnostico.peso,
            codigo=diagnostico.codigo
        )
        self.db.add(diagnostico_nuevo)
        self.db.commit()
        self.db.refresh(diagnostico_nuevo)
        return diagnostico_nuevo


    def listar_diagnosticos(self):
        diagnosticos = self.db.query(Diagnostico).order_by(Diagnostico.nombre).all()
        for d in diagnosticos:
            d.nombre = d.nombre.title()
        return diagnosticos
    

    def get_detail_diagnostic_by_pacient_id(self, paciente_id: int):
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.paciente_id == paciente_id, PeriodoEspera.active == True).first()
        return periodo.detalle

    def get_detail_diagnostic_by_periodo_id(self, periodo_id: int):
        periodo = self.db.query(PeriodoEspera).filter(PeriodoEspera.id == periodo_id).first()
        return periodo.detalle if periodo else ""

    def get_diagnostic_by_pacient_id(self, paciente_id: int):
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id, PeriodoEspera.active == True
            )
            .first()
        )
        diagnosticos = (
            self.db.query(DetalleDiagnostico)
            .filter(DetalleDiagnostico.periodo_espera_id == periodo.id)
            .all()
        )
        diagnostico_ids = [diag.diagnostico_id for diag in diagnosticos]
        return diagnostico_ids

    def get_diagnostic_by_periodo_id(self, periodo_id: int):
        diagnosticos = (
            self.db.query(DetalleDiagnostico)
            .filter(DetalleDiagnostico.periodo_espera_id == periodo_id)
            .all()
        )
        diagnostico_ids = [diag.diagnostico_id for diag in diagnosticos]
        return diagnostico_ids

    def update_diagnostic_by_pacient_id(self, paciente_id: int, diagnosticos: UpdateDiagnosticoRequest):
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(
                PeriodoEspera.paciente_id == paciente_id, PeriodoEspera.active == True
            )
            .first()
        )
        periodo.detalle = diagnosticos.detalle

        self.db.query(DetalleDiagnostico).filter(
            DetalleDiagnostico.periodo_espera_id == periodo.id
        ).delete(synchronize_session=False)

        nuevos_detalles = [
            DetalleDiagnostico(diagnostico_id=diag_id, periodo_espera_id=periodo.id)
            for diag_id in diagnosticos.diagnosticos
        ]
        self.db.add_all(nuevos_detalles)
        self.db.commit()
    
        return

    def update_diagnostic_by_periodo_id(self, periodo_id: int, diagnosticos: UpdateDiagnosticoRequest):
        periodo = (
            self.db.query(PeriodoEspera)
            .filter(PeriodoEspera.id == periodo_id)
            .first()
        )
        
        if not periodo:
            raise ValueError(f"No se encontró el periodo con ID {periodo_id}")
        
        periodo.detalle = diagnosticos.detalle

        # Eliminar diagnósticos anteriores del periodo
        self.db.query(DetalleDiagnostico).filter(
            DetalleDiagnostico.periodo_espera_id == periodo_id
        ).delete(synchronize_session=False)

        # Agregar nuevos diagnósticos
        nuevos_detalles = [
            DetalleDiagnostico(diagnostico_id=diag_id, periodo_espera_id=periodo_id)
            for diag_id in diagnosticos.diagnosticos
        ]
        self.db.add_all(nuevos_detalles)
        self.db.commit()
    
        return
