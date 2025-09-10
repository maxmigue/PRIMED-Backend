from datetime import date
from app.services.DatabaseSevice import waiting_period_by_id
from app.models import Cirugia, PeriodoEspera, CausalesEliminacion
from app.schemas.causal import CausalAsignar
from sqlalchemy.orm import Session


class SurgeryService:
    def __init__(self, db: Session):
        self.db = db

    def agendar_cirugia(self, id: int, fecha: date):
        nueva_cirugia = Cirugia(
            periodo_id=id,
            fecha_programada=fecha,
            estado_cirugia="Programado",
            observaciones=None,
        )

        periodo: PeriodoEspera = waiting_period_by_id(self.db, id)
        periodo.active = False
        periodo.fecha_fin_espera = date.today()

        self.db.add(nueva_cirugia)
        self.db.commit()
        self.db.refresh(nueva_cirugia)

        return nueva_cirugia

    def delete_causal_surgery(self, causal: CausalAsignar):
        cirugia = self.db.query(Cirugia).filter(Cirugia.id == causal.surgery_id).first()

        causal_obj = (
            self.db.query(CausalesEliminacion)
            .filter(CausalesEliminacion.id == causal.causal_id)
            .first()
        )

        # Si no existe la cirugía, la creamos
        if cirugia is None:
            cirugia = Cirugia(
                id=causal.surgery_id,  # solo si puedes establecer el ID manualmente
                observaciones=causal_obj.nombre,
                fecha_salida=date.today(),
                estado_cirugia="Eliminado",
            )
            self.db.add(cirugia)
        else:
            # Si existe, actualizarla
            cirugia.observaciones = causal_obj.nombre
            cirugia.fecha_salida = date.today()
            cirugia.estado_cirugia = "Eliminado"

        self.db.commit()
        self.db.refresh(cirugia)
        return cirugia
