"""
Capa de servicios para la aplicación `armamento`.

Contiene la lógica de ingreso de equipamiento al almacén del SAM DIROPESP,
aplicando la regla diferenciada entre ítems con número de serie obligatorio
e ítems controlados por stock/lote (Linternas Tácticas).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.armamento.models import (
    Equipamiento,
    MovimientoInventario,
    MovimientoInventarioItem,
    TipoEquipamiento,
)


@dataclass(frozen=True)
class IngresoEquipamientoDTO:
    """Estructura de datos de entrada para el ingreso de equipamiento al almacén."""

    tipo_equipamiento_id: int
    modelo: str
    numero_serie: str | None = None
    cantidad: int = 1  # Solo relevante para ítems sin número de serie
    lote_codigo: str | None = None
    marca: str = ""


@dataclass(frozen=True)
class ActualizarEquipamientoDTO:
    """Estructura de datos de entrada para la edición de un ítem de equipamiento."""

    equipamiento_id: int
    modelo: str | None = None
    marca: str | None = None
    numero_serie: str | None = None
    estado: str | None = None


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

        if Equipamiento.objects.filter(
            tipo=tipo, numero_serie=numero_serie
        ).exists():
            raise ValidationError(
                f"Ya existe equipamiento del tipo '{tipo.nombre}' con número de "
                f"serie '{numero_serie}'."
            )

        return Equipamiento.objects.create(
            tipo=tipo,
            modelo=data.modelo,
            numero_serie=numero_serie,
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
            stock_disponible=None,
            lote_codigo=None,
            marca=data.marca,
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
            if data.marca and lote_existente.marca != data.marca:
                lote_existente.marca = data.marca
            lote_existente.stock_disponible = (
                lote_existente.stock_disponible or 0
            ) + data.cantidad
            lote_existente.save(
                update_fields=["marca", "stock_disponible", "actualizado_en"]
            )
            return lote_existente

        return Equipamiento.objects.create(
            tipo=tipo,
            modelo=data.modelo,
            numero_serie=None,
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
            stock_disponible=data.cantidad,
            lote_codigo=data.lote_codigo,
            marca=data.marca,
        )

    @staticmethod
    @transaction.atomic
    def actualizar_equipamiento(data: ActualizarEquipamientoDTO) -> Equipamiento:
        """Edita los metadatos de un ítem existente, revalidando la unicidad de serie."""
        try:
            item = Equipamiento.objects.select_related("tipo").get(pk=data.equipamiento_id)
        except Equipamiento.DoesNotExist as exc:
            raise ValidationError(
                f"No existe equipamiento con id={data.equipamiento_id}."
            ) from exc

        if data.modelo is not None:
            item.modelo = data.modelo

        if data.marca is not None:
            item.marca = data.marca

        if data.estado is not None:
            if data.estado not in Equipamiento.EstadoEquipamiento.values:
                raise ValidationError(f"Estado '{data.estado}' no es válido.")
            item.estado = data.estado

        if data.numero_serie is not None:
            numero_serie = data.numero_serie.strip() or None
            if item.tipo.requiere_numero_serie and not numero_serie:
                raise ValidationError(
                    f"El tipo '{item.tipo.nombre}' exige número de serie obligatorio."
                )
            if numero_serie:
                if Equipamiento.objects.filter(
                    tipo=item.tipo, numero_serie=numero_serie
                ).exclude(pk=item.pk).exists():
                    raise ValidationError(
                        f"Ya existe equipamiento del tipo '{item.tipo.nombre}' con "
                        f"número de serie '{numero_serie}'."
                    )
            item.numero_serie = numero_serie

        item.save()
        return item


# ----------------------------------------------------------------------
# ALTAS / BAJAS del inventario
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class AltaInventarioItemDTO:
    """Ítem a dar de alta: unidad con serie o lote controlado por stock."""

    tipo_equipamiento_id: int
    modelo: str
    marca: str = ""
    numero_serie: str | None = None
    cantidad: int = 1
    lote_codigo: str | None = None


@dataclass(frozen=True)
class BajaInventarioItemDTO:
    """Ítem existente a dar de baja, total o parcialmente (lotes)."""

    equipamiento_id: int
    cantidad: int = 1


@dataclass(frozen=True)
class RegistrarMovimientoDTO:
    """Datos comunes de un movimiento de ALTAS/BAJAS."""

    motivo: str
    documento_tipo: str
    documento_numero: str
    documento_fecha: date
    documento_referencia: str = ""
    observaciones: str = ""
    items: list = field(default_factory=list)


class MovimientoInventarioService:
    """Registra altas y bajas del patrimonio del almacén SAM DIROPESP.

    Un movimiento agrupa uno o varios ítems bajo un mismo motivo y documento
    sustentatorio, permitiendo operar en bloque (cambios significativos) o de
    a uno (casos puntuales) sin duplicar la lógica de ``EquipamientoService``.
    """

    # Estados que impiden dar de baja un equipo: primero debe volver al almacén.
    ESTADOS_NO_BAJA = frozenset(
        {
            Equipamiento.EstadoEquipamiento.ASIGNADO,
            Equipamiento.EstadoEquipamiento.INTERNADO,
        }
    )

    @staticmethod
    @transaction.atomic
    def registrar_alta(
        data: RegistrarMovimientoDTO, usuario=None
    ) -> MovimientoInventario:
        """Da de alta material nuevo (unidades con serie o lotes por stock)."""
        if not data.items:
            raise ValidationError("Debe incluir al menos un ítem para el alta.")

        movimiento = MovimientoInventarioService._crear_cabecera(
            MovimientoInventario.Tipo.ALTA, data, usuario
        )

        for item in data.items:
            try:
                tipo = TipoEquipamiento.objects.get(pk=item.tipo_equipamiento_id)
            except TipoEquipamiento.DoesNotExist as exc:
                raise ValidationError(
                    f"El tipo de equipamiento con id={item.tipo_equipamiento_id} no existe."
                ) from exc

            if tipo.requiere_numero_serie:
                MovimientoInventarioService._alta_con_serie(movimiento, tipo, item)
            else:
                MovimientoInventarioService._alta_sin_serie(movimiento, tipo, item)

        return movimiento

    @staticmethod
    @transaction.atomic
    def registrar_baja(
        data: RegistrarMovimientoDTO, usuario=None
    ) -> MovimientoInventario:
        """Da de baja equipos existentes, en bloque o individualmente."""
        if not data.items:
            raise ValidationError("Debe incluir al menos un ítem para la baja.")

        ids = [item.equipamiento_id for item in data.items]
        if len(ids) != len(set(ids)):
            raise ValidationError(
                "Un mismo equipo no puede repetirse en el mismo movimiento de baja."
            )

        movimiento = MovimientoInventarioService._crear_cabecera(
            MovimientoInventario.Tipo.BAJA, data, usuario
        )

        for item in data.items:
            try:
                equipo = (
                    Equipamiento.objects.select_for_update()
                    .select_related("tipo")
                    .get(pk=item.equipamiento_id)
                )
            except Equipamiento.DoesNotExist as exc:
                raise ValidationError(
                    f"No existe equipamiento con id={item.equipamiento_id}."
                ) from exc

            if equipo.estado == Equipamiento.EstadoEquipamiento.BAJA:
                raise ValidationError(
                    f"El equipo '{equipo}' ya se encuentra dado de baja."
                )

            # Un lote puede conservar stock en almacén mientras una parte está
            # afectada; darlo de baja dejaría unidades en custodia sin respaldo.
            estado_activa = equipo.afectaciones.model.EstadoAfectacion.ACTIVA
            if equipo.afectaciones.filter(estado=estado_activa).exists():
                raise ValidationError(
                    f"El equipo '{equipo}' tiene una afectación activa: debe ser "
                    "devuelto al almacén antes de darlo de baja."
                )

            if equipo.estado in MovimientoInventarioService.ESTADOS_NO_BAJA:
                raise ValidationError(
                    f"El equipo '{equipo}' está en estado {equipo.get_estado_display()}: "
                    "debe ser devuelto al almacén antes de darlo de baja."
                )

            estado_anterior = equipo.estado

            if equipo.numero_serie:
                # Las unidades con serie son indivisibles.
                cantidad = 1
                equipo.estado = Equipamiento.EstadoEquipamiento.BAJA
                equipo.save(update_fields=["estado", "actualizado_en"])
            else:
                cantidad = item.cantidad
                if cantidad <= 0:
                    raise ValidationError(
                        "La cantidad a dar de baja debe ser mayor a cero."
                    )
                stock = equipo.stock_disponible or 0
                if cantidad > stock:
                    raise ValidationError(
                        f"El lote '{equipo}' solo tiene {stock} unidad(es) disponible(s); "
                        f"no se pueden dar de baja {cantidad}."
                    )
                equipo.stock_disponible = stock - cantidad
                if equipo.stock_disponible == 0:
                    equipo.estado = Equipamiento.EstadoEquipamiento.BAJA
                equipo.save(
                    update_fields=["stock_disponible", "estado", "actualizado_en"]
                )

            MovimientoInventarioItem.objects.create(
                movimiento=movimiento,
                equipamiento=equipo,
                tipo_nombre=equipo.tipo.nombre,
                modelo=equipo.modelo,
                marca=equipo.marca,
                numero_serie=equipo.numero_serie or "",
                lote_codigo=equipo.lote_codigo or "",
                cantidad=cantidad,
                estado_anterior=estado_anterior,
                estado_nuevo=equipo.estado,
            )

        return movimiento

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    @staticmethod
    def _crear_cabecera(
        tipo: str, data: RegistrarMovimientoDTO, usuario
    ) -> MovimientoInventario:
        motivo = (data.motivo or "").strip()
        documento_numero = (data.documento_numero or "").strip()
        if not motivo:
            raise ValidationError("El motivo del movimiento es obligatorio.")
        if not documento_numero:
            raise ValidationError("El número del documento sustentatorio es obligatorio.")

        return MovimientoInventario.objects.create(
            tipo=tipo,
            motivo=motivo,
            documento_tipo=data.documento_tipo,
            documento_numero=documento_numero,
            documento_fecha=data.documento_fecha,
            documento_referencia=(data.documento_referencia or "").strip(),
            observaciones=(data.observaciones or "").strip(),
            registrado_por=usuario if getattr(usuario, "is_authenticated", False) else None,
        )

    @staticmethod
    def _alta_con_serie(
        movimiento: MovimientoInventario,
        tipo: TipoEquipamiento,
        item: AltaInventarioItemDTO,
    ) -> MovimientoInventarioItem:
        numero_serie = (item.numero_serie or "").strip()
        if not numero_serie:
            raise ValidationError(
                f"El tipo '{tipo.nombre}' exige número de serie obligatorio."
            )

        existente = (
            Equipamiento.objects.select_for_update()
            .filter(tipo=tipo, numero_serie=numero_serie)
            .first()
        )

        if existente is not None:
            if existente.estado != Equipamiento.EstadoEquipamiento.BAJA:
                raise ValidationError(
                    f"Ya existe equipamiento del tipo '{tipo.nombre}' con número de "
                    f"serie '{numero_serie}'."
                )
            # Reingreso de una unidad que había sido dada de baja.
            estado_anterior = existente.estado
            existente.estado = Equipamiento.EstadoEquipamiento.DISPONIBLE
            existente.modelo = item.modelo or existente.modelo
            existente.marca = item.marca or existente.marca
            existente.save(
                update_fields=["estado", "modelo", "marca", "actualizado_en"]
            )
            equipo = existente
        else:
            estado_anterior = ""
            equipo = Equipamiento.objects.create(
                tipo=tipo,
                modelo=item.modelo,
                marca=item.marca or "",
                numero_serie=numero_serie,
                estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
                stock_disponible=None,
                lote_codigo=None,
            )

        return MovimientoInventarioItem.objects.create(
            movimiento=movimiento,
            equipamiento=equipo,
            tipo_nombre=tipo.nombre,
            modelo=equipo.modelo,
            marca=equipo.marca,
            numero_serie=equipo.numero_serie or "",
            lote_codigo="",
            cantidad=1,
            estado_anterior=estado_anterior,
            estado_nuevo=equipo.estado,
        )

    @staticmethod
    def _alta_sin_serie(
        movimiento: MovimientoInventario,
        tipo: TipoEquipamiento,
        item: AltaInventarioItemDTO,
    ) -> MovimientoInventarioItem:
        if item.numero_serie:
            raise ValidationError(
                f"El tipo '{tipo.nombre}' no admite número de serie individual; "
                "utilice control por stock/lote."
            )

        cantidad = item.cantidad
        if cantidad <= 0:
            raise ValidationError(
                "La cantidad a dar de alta debe ser mayor a cero para ítems sin serie."
            )

        lote_codigo = (item.lote_codigo or "").strip() or None

        lote = (
            Equipamiento.objects.select_for_update()
            .filter(
                tipo=tipo,
                modelo=item.modelo,
                lote_codigo=lote_codigo,
                numero_serie__isnull=True,
            )
            .first()
        )

        if lote is not None:
            estado_anterior = lote.estado
            lote.stock_disponible = (lote.stock_disponible or 0) + cantidad
            lote.estado = Equipamiento.EstadoEquipamiento.DISPONIBLE
            if item.marca:
                lote.marca = item.marca
            lote.save(
                update_fields=[
                    "stock_disponible",
                    "estado",
                    "marca",
                    "actualizado_en",
                ]
            )
            equipo = lote
        else:
            estado_anterior = ""
            equipo = Equipamiento.objects.create(
                tipo=tipo,
                modelo=item.modelo,
                marca=item.marca or "",
                numero_serie=None,
                estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
                stock_disponible=cantidad,
                lote_codigo=lote_codigo,
            )

        return MovimientoInventarioItem.objects.create(
            movimiento=movimiento,
            equipamiento=equipo,
            tipo_nombre=tipo.nombre,
            modelo=equipo.modelo,
            marca=equipo.marca,
            numero_serie="",
            lote_codigo=equipo.lote_codigo or "",
            cantidad=cantidad,
            estado_anterior=estado_anterior,
            estado_nuevo=equipo.estado,
        )
