from sqlalchemy.orm import Session
from sqlalchemy.exc import NoResultFound, IntegrityError

from app.models import Diagnostico, TipoCirucia, DetalleDiagnostico
from app.schemas.diagnostico import DiagnosticoCreate, DiagnosticoUpdate

class DiagnosticoService:
    def __init__(self, db: Session):
        self.db = db

    def create_diagnostico(self, diagnostico: DiagnosticoCreate) -> Diagnostico:
        # Validar que tipo_cirugia_id exista
        tipo_cirugia = self.db.query(TipoCirucia).filter(
            TipoCirucia.id == diagnostico.tipo_cirugia_id
        ).first()
        if not tipo_cirugia:
            raise NoResultFound(f"TipoCirugia with id {diagnostico.tipo_cirugia_id} not found")
        
        db_diagnostico = Diagnostico(**diagnostico.model_dump())
        self.db.add(db_diagnostico)
        try:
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
        
        # Validar que tipo_cirugia_id exista si se intenta cambiar
        if "tipo_cirugia_id" in update_data and update_data["tipo_cirugia_id"] is not None:
            tipo_cirugia = self.db.query(TipoCirucia).filter(
                TipoCirucia.id == update_data["tipo_cirugia_id"]
            ).first()
            if not tipo_cirugia:
                raise NoResultFound(f"TipoCirugia with id {update_data['tipo_cirugia_id']} not found")
        
        for key, value in update_data.items():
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
        
        # Bloquear eliminación si el diagnóstico está en uso
        uso_count = self.db.query(DetalleDiagnostico).filter(
            DetalleDiagnostico.diagnostico_id == diagnostico_id
        ).count()
        
        if uso_count > 0:
            raise ValueError(
                f"No se puede eliminar el diagnóstico porque está en uso en {uso_count} período(s) de espera. "
                "Debe remover el diagnóstico de los períodos antes de eliminarlo."
            )
        
        try:
            self.db.delete(db_diagnostico)
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error al eliminar diagnóstico: {str(e)}")

    def assign_tipo_cirugia(self, diagnostico_id: int, tipo_cirugia_id: int) -> Diagnostico:
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        tipo_cirugia = self.db.query(TipoCirucia).filter(TipoCirucia.id == tipo_cirugia_id).first()
        if not tipo_cirugia:
            raise NoResultFound(f"TipoCirugia with id {tipo_cirugia_id} not found")
        
        db_diagnostico.tipo_cirugia_id = tipo_cirugia_id
        try:
            self.db.commit()
            self.db.refresh(db_diagnostico)
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error al asignar tipo de cirugía: {str(e)}")
        return db_diagnostico

    def get_all_tipo_cirugias(self) -> list[TipoCirucia]:
        return self.db.query(TipoCirucia).all()
