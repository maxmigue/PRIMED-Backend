from sqlalchemy.orm import Session
from sqlalchemy.exc import NoResultFound, IntegrityError

from app.models import Diagnostico, TipoCirugia
from app.schemas.diagnostico import DiagnosticoCreate, DiagnosticoUpdate

class DiagnosticoService:
    def __init__(self, db: Session):
        self.db = db

    def create_diagnostico(self, diagnostico: DiagnosticoCreate) -> Diagnostico:
        db_diagnostico = Diagnostico(**diagnostico.model_dump())
        self.db.add(db_diagnostico)
        self.db.commit()
        self.db.refresh(db_diagnostico)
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
        for key, value in update_data.items():
            setattr(db_diagnostico, key, value)
        self.db.commit()
        self.db.refresh(db_diagnostico)
        return db_diagnostico

    def delete_diagnostico(self, diagnostico_id: int):
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        self.db.delete(db_diagnostico)
        self.db.commit()

    def assign_tipo_cirugia(self, diagnostico_id: int, tipo_cirugia_id: int) -> Diagnostico:
        db_diagnostico = self.get_diagnostico_by_id(diagnostico_id)
        tipo_cirugia = self.db.query(TipoCirugia).filter(TipoCirugia.id == tipo_cirugia_id).first()
        if not tipo_cirugia:
            raise NoResultFound(f"TipoCirugia with id {tipo_cirugia_id} not found")
        
        db_diagnostico.tipo_cirugia_id = tipo_cirugia_id
        self.db.commit()
        self.db.refresh(db_diagnostico)
        return db_diagnostico

    def get_all_tipo_cirugias(self) -> list[TipoCirugia]:
        return self.db.query(TipoCirugia).all()
