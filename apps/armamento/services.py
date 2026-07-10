"""
Capa de servicios para la aplicación `armamento`.

Contiene la lógica de ingreso de equipamiento al almacén del SAM DIROPESP,
aplicando la regla diferenciada entre ítems con número de serie obligatorio
e ítems controlados por stock/lote (Linternas Tácticas).
"""

from __future__ import annotations

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.armamento.models import Equipamiento, TipoEquipamiento


@dataclass(frozen=True)
class IngresoEquipamientoDTO:
    """Estructura de datos de entrada para el ingreso de equipamiento al almacén."""

    tipo_equipamiento_id: int
    modelo: str
    numero_serie: str | None = None
    cantidad: int = 1  # Solo relevante para ítems sin número de serie
    lote_codigo: str | None = None


class EquipamientoService:
    """Servicio encargado de las operaciones de negocio sobre `Equipamiento`."""

    @staticmethod
    @transaction.atomic
    def ingresar_equipamiento(data: IngresoEquipamientoDTO) -> Equipamiento:
        """
        Registra el ingreso de equipamiento al almacén del SAM DIROPESP.

        Reglas de negocio aplicadas:
        - Si `tipo.requiere_numero_serie` es True (Fusiles, Miras, Cascos,
          Placas): el número de serie es OBLIGATORIO y debe ser único.
          Se crea UN registro por unidad física.
        - Si `tipo.requiere_numero_serie` es False (Linternas Tácticas):
          el número de serie se omite. Si ya existe un registro de ese
          mismo modelo/lote, se incrementa su `stock_disponible`; si no
          existe, se crea un nuevo registro de lote.

        Args:
            data: DTO con los datos del ingreso.

        Returns:
            La instancia de `Equipamiento` creada o actualizada.

        Raises:
            ValidationError: Si el tipo de equipamiento no existe, si falta
                el número de serie siendo obligatorio, si el número de serie
                ya existe, o si la cantidad es inválida.
        """
        try:
            tipo = TipoEquipamiento.objects.get(pk=data.tipo_equipamiento_id)
        except TipoEquipamiento.DoesNotExist as exc:
            raise ValidationError(
                f"El tipo de equipamiento con id={data.tipo_equipamiento_id} no existe."
            ) from exc

        if tipo.requiere_numero_serie:
            return EquipamientoService._ingresar_item_con_serie(tipo, data)
        return EquipamientoService._ingresar_item_sin_serie(tipo, data)

    @staticmethod
    def _ingresar_item_con_serie(
        tipo: TipoEquipamiento, data: IngresoEquipamientoDTO
    ) -> Equipamiento:
        """
        Maneja el ingreso de un ítem que EXIGE número de serie
        (Fusiles ARAD5/SIG SAUER, Miras Holográficas, Cascos, Placas Balísticas).
        """
        if not data.numero_serie or not data.numero_serie.strip():
            raise ValidationError(
                f"El tipo '{tipo.nombre}' exige número de serie obligatorio."
            )

        numero_serie = data.numero_serie.strip()

        if Equipamiento.objects.filter(numero_serie=numero_serie).exists():
            raise ValidationError(
                f"Ya existe equipamiento registrado con número de serie '{numero_serie}'."
            )

        return Equipamiento.objects.create(
            tipo=tipo,
            modelo=data.modelo,
            numero_serie=numero_serie,
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
            stock_disponible=None,
            lote_codigo=None,
        )

    @staticmethod
    def _ingresar_item_sin_serie(
        tipo: TipoEquipamiento, data: IngresoEquipamientoDTO
    ) -> Equipamiento:
        """
        Maneja el ingreso de un ítem SIN número de serie, controlado por
        stock/lote (Ej: Linternas Tácticas).
        """
        if data.cantidad <= 0:
            raise ValidationError(
                "La cantidad a ingresar debe ser mayor a cero para ítems sin serie."
            )

        if data.numero_serie:
            raise ValidationError(
                f"El tipo '{tipo.nombre}' no admite número de serie individual; "
                "utilice control por stock/lote."
            )

        # Se busca un lote existente del mismo tipo, modelo y código de lote
        # para incrementar el stock en lugar de duplicar registros.
        lote_existente = Equipamiento.objects.filter(
            tipo=tipo,
            modelo=data.modelo,
            lote_codigo=data.lote_codigo,
            numero_serie__isnull=True,
        ).first()

        if lote_existente:
            lote_existente.stock_disponible = (
                lote_existente.stock_disponible or 0
            ) + data.cantidad
            lote_existente.save(update_fields=["stock_disponible", "actualizado_en"])
            return lote_existente

        return Equipamiento.objects.create(
            tipo=tipo,
            modelo=data.modelo,
            numero_serie=None,
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
            stock_disponible=data.cantidad,
            lote_codigo=data.lote_codigo,
        )
