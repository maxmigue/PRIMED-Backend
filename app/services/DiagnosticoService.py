from sqlalchemy.orm import Session
from sqlalchemy.exc import NoResultFound, IntegrityError

from app.models import Diagnostico, TipoCirucia, DetalleDiagnostico, DiagnosticoTipoCirugia
from app.schemas.diagnostico import DiagnosticoCreate, DiagnosticoUpdate

class DiagnosticoService:
    def __init__(self, db: Session):
        self.db = db

    def create_diagnostico(self, diagnostico: DiagnosticoCreate) -> Diagnostico:
        # Validar que los tipos de cirugía existan
        if diagnostico.tipos_cirugia_ids:
            tipos_cirugia = self.db.query(TipoCirucia).filter(
                TipoCirucia.id.in_(diagnostico.tipos_cirugia_ids)
            ).all()
            
            if len(tipos_cirugia) != len(diagnostico.tipos_cirugia_ids):
                raise NoResultFound("Uno o más Tipo de Cirugía no encontrados")
        
        db_diagnostico = Diagnostico(
            codigo=diagnostico.codigo,
            nombre=diagnostico.nombre,
            peso=diagnostico.peso
        )
        
        try:
            self.db.add(db_diagnostico)
            self.db.flush()
            
            # Agregar tipos de cirugía
            if diagnostico.tipos_cirugia_ids:
                for tipo_id in diagnostico.tipos_cirugia_ids:
                    detalle_tipo = DiagnosticoTipoCirugia(
                        diagnostico_id=db_diagnostico.id,
                        tipo_cirugia_id=tipo_id
                    )
                    self.db.add(detalle_tipo)
            
            self.db.commit()
            self.db.refresh(db_diagnostico)
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error al crear diagnóstico: {str(e)}")
        return db_diagnostico

    def get_diagnostico_by_id(self, diagnostico_id: int) -> Diagnostico:
        diagnostico = self.db.query(Diagnostico).filter(Diagnostico.id == diagnostico_id).first()
        if not diagnostico:
            raise NoResultFound(f"Diagnostico with id {diagnostico_id} not found")
        return diagnostico

    def get_all_diagnosticos(self, skip: int = 0, limit: int = 100) -> list[Diagnostico]:
        return self.db.query(Diagnostico).offset(skip).limit(limit).all()

    def update_diagnostico(self, diagnostico_id: int, diagnostico_update: DiagnosticoUpdate) -> Diagnostico:
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        update_data = diagnostico_update.model_dump(exclude_unset=True)
        
        # Validar que tipos_cirugia_ids existan si se intenta cambiar
        if "tipos_cirugia_ids" in update_data and update_data["tipos_cirugia_ids"] is not None:
            tipos_cirugia = self.db.query(TipoCirucia).filter(
                TipoCirucia.id.in_(update_data["tipos_cirugia_ids"])
            ).all()
            
            if len(tipos_cirugia) != len(update_data["tipos_cirugia_ids"]):
                raise NoResultFound("Uno o más Tipo de Cirugía no encontrados")
            
            # Actualizar tipos de cirugía
            tipos_cirugia_ids = update_data.pop("tipos_cirugia_ids")
            self.db.query(DiagnosticoTipoCirugia).filter(
                DiagnosticoTipoCirugia.diagnostico_id == diagnostico_id
            ).delete()
            
            for tipo_id in tipos_cirugia_ids:
                detalle_tipo = DiagnosticoTipoCirugia(
                    diagnostico_id=diagnostico_id,
                    tipo_cirugia_id=tipo_id
                )
                self.db.add(detalle_tipo)
        
        for key, value in update_data.items():
            if key != "tipos_cirugia_ids":
                setattr(db_diagnostico, key, value)
        
        try:
            self.db.commit()
            self.db.refresh(db_diagnostico)
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error al actualizar diagnóstico: {str(e)}")
        return db_diagnostico

    def delete_diagnostico(self, diagnostico_id: int):
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        
        # Actualizar registros que referencian este diagnóstico a NULL
        self.db.query(DetalleDiagnostico).filter(
            DetalleDiagnostico.diagnostico_id == diagnostico_id
        ).update({DetalleDiagnostico.diagnostico_id: None})
        
        try:
            self.db.delete(db_diagnostico)
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error al eliminar diagnóstico: {str(e)}")

    def add_tipo_cirugia(self, diagnostico_id: int, tipo_cirugia_id: int) -> Diagnostico:
        """Agregar un tipo de cirugía a un diagnóstico"""
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        tipo_cirugia = self.db.query(TipoCirucia).filter(TipoCirucia.id == tipo_cirugia_id).first()
        
        if not tipo_cirugia:
            raise NoResultFound(f"TipoCirugia with id {tipo_cirugia_id} not found")
        
        # Verificar si ya existe
        existe = self.db.query(DiagnosticoTipoCirugia).filter(
            DiagnosticoTipoCirugia.diagnostico_id == diagnostico_id,
            DiagnosticoTipoCirugia.tipo_cirugia_id == tipo_cirugia_id
        ).first()
        
        if not existe:
            detalle_tipo = DiagnosticoTipoCirugia(
                diagnostico_id=diagnostico_id,
                tipo_cirugia_id=tipo_cirugia_id
            )
            try:
                self.db.add(detalle_tipo)
                self.db.commit()
                self.db.refresh(db_diagnostico)
            except IntegrityError as e:
                self.db.rollback()
                raise ValueError(f"Error al agregar tipo de cirugía: {str(e)}")
        
        return db_diagnostico

    def remove_tipo_cirugia(self, diagnostico_id: int, tipo_cirugia_id: int) -> Diagnostico:
        """Remover un tipo de cirugía de un diagnóstico sin eliminar el diagnóstico"""
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        
        try:
            self.db.query(DiagnosticoTipoCirugia).filter(
                DiagnosticoTipoCirugia.diagnostico_id == diagnostico_id,
                DiagnosticoTipoCirugia.tipo_cirugia_id == tipo_cirugia_id
            ).delete()
            self.db.commit()
            self.db.refresh(db_diagnostico)
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error al remover tipo de cirugía: {str(e)}")
        
        return db_diagnostico

    def get_all_tipo_cirugias(self) -> list[TipoCirucia]:
        return self.db.query(TipoCirucia).all()
