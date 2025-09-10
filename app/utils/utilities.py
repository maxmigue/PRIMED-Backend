# File: app/utils/utilities.py
# Created: 2025-08-10

"""
Módulo de utilidades para el proyecto.
"""

from __future__ import annotations
from datetime import date, datetime
from typing import Optional, List
import math

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.models import PeriodoEspera  # <-- necesario para calcular P75 desde BD


class Utilities:
    def __init__(self, db: Session):
        self.db = db
        # cache simple: { cutoff_date: threshold_days_int }
        self._p75_cache: dict[date, Optional[int]] = {}

    def is_comges(
        self,
        fecha_ingreso: Optional[date],
        *,
        p75_threshold_days: Optional[int] = None,
        today: Optional[date] = None,
    ) -> bool:
        """
        Determina si un paciente califica como COMGES ajustado al año actual.

        Criterio:
        - Mediana (mismo año de ejecución): ingreso en el año actual.
        - P75 (línea base 31-12 del año anterior): ingreso <= corte y
          antigüedad al corte >= umbral P75 (dinámico si no se provee).
        """
        if fecha_ingreso is None:
            return False

        if today is None:
            today = date.today()

        current_year = today.year
        p75_cutoff_date = date(current_year - 1, 12, 31)

        # 1) Mediana: mismo año
        if fecha_ingreso.year == current_year:
            return True

        # 2) P75: ingreso <= corte y sobre el umbral
        if fecha_ingreso <= p75_cutoff_date:
            threshold = (
                p75_threshold_days
                if p75_threshold_days is not None
                else self._get_or_compute_p75_threshold_days(p75_cutoff_date)
            )
            if threshold is None:
                # sin umbral calculable, no marcar por P75
                return False

            antiguedad_al_corte = (p75_cutoff_date - fecha_ingreso).days
            return antiguedad_al_corte >= threshold

        # no cumple ninguno
        return False

    # -------------------------
    # Helpers privados
    # -------------------------
    def _get_or_compute_p75_threshold_days(self, cutoff: date) -> Optional[int]:
        # caché por año de corte
        if cutoff in self._p75_cache:
            return self._p75_cache[cutoff]

        threshold = self._compute_p75_threshold_days(cutoff)
        self._p75_cache[cutoff] = threshold
        return threshold

    def _compute_p75_threshold_days(self, cutoff: date) -> Optional[int]:
        """
        Calcula el percentil 75 (en días) de espera al 'cutoff' para pacientes que
        estaban en lista a esa fecha:
          - fecha_ingreso <= cutoff
          - y (sin fecha_fin) o (fecha_fin >= cutoff)  -> seguían en lista al corte
        """
        cutoff_dt = datetime.combine(cutoff, datetime.min.time())

        q = (
            self.db.query(PeriodoEspera.fecha_inicio_espera, PeriodoEspera.fecha_fin_espera)
            .filter(PeriodoEspera.fecha_inicio_espera <= cutoff_dt)
            .filter(
                or_(
                    PeriodoEspera.fecha_fin_espera.is_(None),
                    PeriodoEspera.fecha_fin_espera >= cutoff_dt,
                )
            )
        )

        rows = q.all()
        if not rows:
            return None

        dias: List[int] = []
        for fi_dt, ff_dt in rows:
            if fi_dt is None:
                continue
            fi = fi_dt.date()
            dias.append((cutoff - fi).days)

        if not dias:
            return None

        dias.sort()
        n = len(dias)
        # índice tipo "nearest-rank": ceil(0.75*n) - 1
        idx = max(0, math.ceil(0.75 * n) - 1)
        return dias[idx]
