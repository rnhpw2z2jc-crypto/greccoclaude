"""
Modelos de dominio para la aplicación `alertas`.

Re-exporta el modelo `Alerta` definido en `apps.auditoria.models` para
mantener compatibilidad con imports existentes en vistas y serializers.
"""

from __future__ import annotations

from apps.auditoria.models import Alerta

__all__ = ["Alerta"]
