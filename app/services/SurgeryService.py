from datetime import date, datetime

from app.services.DatabaseSevice import waiting_period_by_id
from app.services.CausalesService import CausalesService
from app.models import Cirugia, PeriodoEspera, CausalesEliminacion
from app.schemas.causal import CausalAsignar
from sqlalchemy.orm import Session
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
        Elimina una cirugía por causal con lógica condicional y validaciones de fecha:
        
        - Si causal.numero == 15 (RETORNO) + surgery_id presente (PACIENTES SELECCIONADOS):
          - Desprogramar cirugía (cambiar a estado "Cancelado")
          - Resetear causal, fecha_salida, fecha_fin_espera a null
          - Mantener active=true (período permanece activo en lista)
          - Preservar fecha_inicio_espera y toda información
          
        - Si causal.numero == 15 (RETORNO) SIN surgery_id (LISTA PRIORIZADA):
          - Se trata como eliminación definitiva (mismo flujo que otro causal)
          - Marcar cirugía como "Eliminado"
          - Registrar causal de retorno y fecha_salida
          - Cerrar período (active=false)
          
        - Si causal.numero != 15 (OTRO CAUSAL - EGRESO DEFINITIVO):
          - VALIDACIÓN: fecha_evento (si llega) debe ser <= hoy, si es futura: HTTP 400
          - Usar fecha_evento si llegó, sino usar hoy como fallback
          - Normalizar fecha a datetime (inicio de día)
          - Marcar cirugía como "Eliminado"
          - Registrar causal y fecha_salida
          - Cerrar período (active=false, fecha_fin_espera)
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
            
            # Retorno (causal 15) SOLO funciona si surgery_id está presente (pacientes seleccionados)
            # Si surgery_id está ausente (lista priorizada), se trata como eliminación definitiva
            if is_retorno and causal.surgery_id is not None:
                # ===== CASO A: CAUSAL 15 CON SURGERY_ID - REINGRESO A LISTA ESPERA =====
                # 1. Si existe cirugía, cambiarla a "Cancelado"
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
                # ===== CASO B: ELIMINACIÓN DEFINITIVA =====
                # Incluye: causales no-retorno + causal 15 sin surgery_id (lista priorizada)
                # VALIDACIÓN DE FECHA: solo para causales no-retorno (aplica fecha si viene)
                fecha_salida_norm = None
                
                if causal.fecha_evento is not None:
                    # Validar que fecha no sea futura
                    if causal.fecha_evento > date.today():
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="La fecha de eliminación no puede ser futura"
                        )
                    # Normalizar a datetime (inicio de día)
                    fecha_salida_norm = datetime(
                        year=causal.fecha_evento.year,
                        month=causal.fecha_evento.month,
                        day=causal.fecha_evento.day,
                        hour=0,
                        minute=0,
                        second=0
                    )
                else:
                    # Fallback: usar hoy como inicio de día
                    hoy = date.today()
                    fecha_salida_norm = datetime(
                        year=hoy.year,
                        month=hoy.month,
                        day=hoy.day,
                        hour=0,
                        minute=0,
                        second=0
                    )
                
                # 1. Marcar cirugía como "Eliminado"
                if cirugia:
                    cirugia.estado_cirugia = "Eliminado"
                
                # 2. Registrar causal y fecha de salida
                periodo.causal = nombre_causal
                periodo.fecha_salida = fecha_salida_norm
                
                # 3. Cerrar período
                if periodo.fecha_fin_espera is None:
                    período_fin = date.today()
                    periodo.fecha_fin_espera = datetime(
                        year=período_fin.year,
                        month=período_fin.month,
                        day=período_fin.day,
                        hour=0,
                        minute=0,
                        second=0
                    )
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