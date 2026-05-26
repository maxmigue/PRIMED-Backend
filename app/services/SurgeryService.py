from datetime import date

from app.services.DatabaseSevice import waiting_period_by_id
from app.services.CausalesService import CausalesService
from app.models import Cirugia, PeriodoEspera, CausalesEliminacion
from app.schemas.causal import CausalAsignar
from sqlalchemy.orm import Session
from datetime import date, datetime
from fastapi import HTTPException, status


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
        """
        Elimina una cirugía por causal con lógica condicional:
        
        - Si causal.numero == 15 (RETORNO A LISTA ESPERA):
          - Desprogramar cirugía (mantener pero cambiar a estado "Cancelado")
          - Resetear causal, fecha_salida, fecha_fin_espera a null
          - Mantener active=true (período permanece activo en lista)
          - Preservar fecha_inicio_espera y toda información
          
        - Si causal.numero != 15 (EGRESO DEFINITIVO):
          - Marcar cirugía como "Eliminado"
          - Cerrar período (active=false, fecha_fin_espera=today())
          - Registrar causal y fecha_salida
        """
        cirugia = None
        periodo = None
        
        try:
            # Validación 1: obtener periodo
            if causal.periodo_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="periodo_id es requerido"
                )
            
            periodo = (
                self.db.query(PeriodoEspera)
                .filter(PeriodoEspera.id == causal.periodo_id)
                .first()
            )
            if not periodo:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Período {causal.periodo_id} no encontrado"
                )
            
            # Validación 2: obtener número de causal
            causales_service = CausalesService(self.db)
            try:
                numero_causal = causales_service.obtener_numero_causal_por_id(causal.causal_id)
                nombre_causal = causales_service.obtener_nombre_causal_por_id(causal.causal_id)
            except ValueError as e:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=str(e)
                )
            
            # Validación 3: obtener cirugía si se proporciona
            if causal.surgery_id is not None:
                cirugia = (
                    self.db.query(Cirugia)
                    .filter(Cirugia.id == causal.surgery_id)
                    .first()
                )
                if not cirugia:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Cirugía {causal.surgery_id} no encontrada"
                    )
            
            # LÓGICA CONDICIONAL POR CAUSAL
            is_retorno = causales_service.es_causal_retorno(numero_causal)
            
            if is_retorno:
                # ===== CASO A: CAUSAL 15 - RETORNO A LISTA ESPERA =====
                # 1. Si existe cirugía, cambiarla a "Cancelado" (no "Eliminado")
                if cirugia:
                    cirugia.estado_cirugia = "Cancelado"
                
                # 2. Resetear campos de salida del período
                periodo.causal = None
                periodo.fecha_salida = None
                periodo.fecha_fin_espera = None
                
                # 3. Asegurar que período permanece activo
                periodo.active = True
                
                # PRESERVAR: fecha_inicio_espera NO se modifica
                # PRESERVAR: toda la información médica, psicosocial, diagnósticos, patologías
                
            else:
                # ===== CASO B: OTRO CAUSAL - EGRESO DEFINITIVO =====
                # 1. Marcar cirugía como "Eliminado"
                if cirugia:
                    cirugia.estado_cirugia = "Eliminado"
                
                # 2. Registrar causal y fecha de salida
                periodo.causal = nombre_causal
                periodo.fecha_salida = date.today()
                
                # 3. Cerrar período
                if periodo.fecha_fin_espera is None:
                    periodo.fecha_fin_espera = date.today()
                periodo.active = False
            
            # COMMIT TRANSACCIÓN ATÓMICA
            self.db.commit()
            
            # Refresh para obtener valores actualizados
            if cirugia:
                self.db.refresh(cirugia)
            if periodo:
                self.db.refresh(periodo)
            
            return {
                "cirugia": cirugia,
                "periodo": periodo,
                "causal_numero": numero_causal,
                "es_retorno": is_retorno
            }
            
        except HTTPException:
            self.db.rollback()
            raise
        except Exception as e:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error al procesar eliminación: {str(e)}"
            )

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