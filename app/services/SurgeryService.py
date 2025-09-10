from datetime import date

from app.services.DatabaseSevice import waiting_period_by_id
from app.models import Cirugia, PeriodoEspera, CausalesEliminacion
from app.schemas.causal import CausalAsignar
from sqlalchemy.orm import Session
from datetime import date, datetime


class SurgeryService:
    def __init__(self, db: Session):
        self.db = db

    def agendar_cirugia(self, id: int, fecha: date):
        nueva_cirugia = Cirugia(
            periodo_id=id,
            fecha_programada=fecha,
            estado_cirugia="Programado",
        )

        periodo: PeriodoEspera = waiting_period_by_id(self.db, id)
        periodo.active = False
        periodo.fecha_fin_espera = date.today()

        self.db.add(nueva_cirugia)
        self.db.commit()
        self.db.refresh(nueva_cirugia)

        return nueva_cirugia

    def delete_causal_surgery(self, causal: CausalAsignar):
        cirugia = None
        periodo = None

        # Buscar causal
        causal_obj = (
            self.db.query(CausalesEliminacion)
            .filter(CausalesEliminacion.id == causal.causal_id)
            .first()
        )

        # Buscar periodo (si se pasa un id)
        if causal.periodo_id is not None:
            periodo = (
                self.db.query(PeriodoEspera)
                .filter(PeriodoEspera.id == causal.periodo_id)
                .first()
            )
            if periodo and causal_obj:
                periodo.causal = causal_obj.nombre
                periodo.fecha_salida = date.today()
            if periodo.fecha_fin_espera is None:
                periodo.fecha_fin_espera = date.today()
                periodo.active = False

        # Buscar cirugía (si se pasa un id)
        if causal.surgery_id is not None:
            cirugia = (
                self.db.query(Cirugia).filter(Cirugia.id == causal.surgery_id).first()
            )
            if cirugia:
                cirugia.estado_cirugia = "Eliminado"

        self.db.commit()

        if cirugia:
            self.db.refresh(cirugia)
        if periodo:
            self.db.refresh(periodo)

        return cirugia

    def reprogramar_cirugia(self, periodo_id: int, fecha: date):
        # 1) Cancelar todas las cirugías "Programado" existentes de ese período (si hay)
        (
            self.db.query(Cirugia)
            .filter(Cirugia.periodo_id == periodo_id,
                    Cirugia.estado_cirugia == "Programado")
            .update({Cirugia.estado_cirugia: "Cancelado"}, synchronize_session=False)
        )

        # 2) Crear la nueva programación
        nueva = Cirugia(
            periodo_id=periodo_id,
            fecha_programada=datetime(year=fecha.year, month=fecha.month, day=fecha.day),
            estado_cirugia="Programado",
        )
        self.db.add(nueva)

        # 3) Persistir y devolver la NUEVA
        self.db.commit()
        self.db.refresh(nueva)
        return nueva
    def cancelar_cirugia(self, cirugia_id: int):
        cirugia = self.db.query(Cirugia).filter(Cirugia.id == cirugia_id).first()
        cirugia.estado_cirugia = "Cancelado"
        self.db.commit()
        self.db.refresh(cirugia)
        return cirugia