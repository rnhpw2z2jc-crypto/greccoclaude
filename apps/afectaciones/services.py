

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.afectaciones.models import Afectacion
from apps.armamento.models import Equipamiento
from apps.personal.models import Personal
from apps.personal.services import PersonalService


# ======================================================================
# DTOs de entrada
# ======================================================================
@dataclass(frozen=True)
class SolicitudAfectacionDTO:
    """Datos de entrada para solicitar la afectación de un equipamiento."""

    personal_id: int
    equipamiento_id: int
    autorizado_por_id: int | None = None
    encargado_id: int | None = None
    cantidad: int = 1
    observaciones: str = ""
    registrar_novedad: bool = False


@dataclass(frozen=True)
class DevolucionDTO:
    """Datos de entrada para procesar la devolución de una afectación."""

    afectacion_id: int
    estado_devolucion: str = Afectacion.EstadoDevolucion.BUEN_ESTADO
    observaciones: str = ""


@dataclass(frozen=True)
class ActualizarAfectacionDTO:
    """Datos de entrada para editar una afectación existente.

    Reglas:
    - `personal_id` y `cantidad` solo se permiten si la afectación está ACTIVA.
    - `cantidad` solo aplica a ítems sin número de serie (lote); para ítems
      serializados siempre es 1.
    - `equipamiento` NO se edita: cambiar de equipo equivale a eliminar la
      afectación y crear una nueva.
    """

    afectacion_id: int
    personal_id: int | None = None
    cantidad: int | None = None
    observaciones: str | None = None


@dataclass(frozen=True)
class ItemKitDTO:
    """Un ítem individual dentro de una solicitud de dotación completa (kit)."""

    equipamiento_id: int
    cantidad: int = 1


@dataclass(frozen=True)
class SolicitudKitDTO:
    """Datos de entrada para afectar una dotación completa a un efectivo."""

    personal_id: int
    items: list[ItemKitDTO]
    autorizado_por_id: int | None = None
    encargado_id: int | None = None
    observaciones: str = ""
    registrar_novedad: bool = False


# ======================================================================
# Correlativo de acta por efectivo
# ======================================================================
def correlativo_acta_por_efectivo(personal_id: int) -> int:
    """Ordinal del ACTA por EFECTIVO policial (no por ítem).

    Cada policía recibe su número según el orden cronológico en que se le
    generó su primera afectación; los ítems de un mismo kit o dotación no
    consumen correlativos adicionales.
    """
    from django.db.models import Min

    primeras = (
        Afectacion.objects.values("personal")
        .annotate(primera_fecha=Min("fecha_afectacion"), primera_id=Min("id"))
        .order_by("primera_fecha", "primera_id")
    )
    orden = {fila["personal"]: indice for indice, fila in enumerate(primeras, start=1)}
    return orden.get(personal_id) or 1


# ======================================================================
# Servicio principal: Afectación y Devolución
# ======================================================================
class AfectacionService:
    """Servicio encargado de la lógica de asignación y devolución de equipamiento."""

    # ------------------------------------------------------------------
    # Afectación individual
    # ------------------------------------------------------------------
    @staticmethod
    @transaction.atomic
    def afectar_equipamiento(data: SolicitudAfectacionDTO) -> Afectacion:
        """
        Asigna una unidad o cantidad de equipamiento a un efectivo policial.

        Flujo de validación:
        1. El efectivo debe existir y estar APTO para el servicio (estado ACTIVO).
        2. El equipamiento debe existir.
        3. Si el equipamiento tiene número de serie: debe estar DISPONIBLE
           y no tener ninguna afectación ACTIVA vigente.
        4. Si el equipamiento NO tiene número de serie (lote): debe existir
           stock suficiente para la cantidad solicitada.

        Args:
            data: DTO con los datos de la solicitud de afectación.

        Returns:
            La instancia de `Afectacion` creada, en estado ACTIVA.

        Raises:
            ValidationError: Ante cualquier incumplimiento de las reglas
                de negocio descritas.
        """
        personal = AfectacionService._obtener_personal_apto(data.personal_id)

        try:
            equipamiento = Equipamiento.objects.select_for_update().get(
                pk=data.equipamiento_id
            )
        except Equipamiento.DoesNotExist as exc:
            raise ValidationError(
                f"No existe equipamiento con id={data.equipamiento_id}."
            ) from exc

        autorizado_por = None
        if data.autorizado_por_id is not None:
            autorizado_por = AfectacionService._obtener_autorizador(
                data.autorizado_por_id
            )

        encargado = None
        if data.encargado_id is not None:
            encargado = AfectacionService._obtener_autorizador(
                data.encargado_id
            )

        if equipamiento.numero_serie:
            afectacion = AfectacionService._afectar_item_con_serie(
                personal, equipamiento, autorizado_por, encargado, data.observaciones
            )
        else:
            afectacion = AfectacionService._afectar_item_sin_serie(
                personal, equipamiento, autorizado_por, encargado,
                data.cantidad, data.observaciones,
            )

        # El efectivo queda con novedad abierta para regularizar (control de 7 días).
        if data.registrar_novedad:
            from apps.personal.services import PersonalService

            PersonalService.registrar_novedad(personal)

        return afectacion

    @staticmethod
    def _afectar_item_con_serie(
        personal: Personal,
        equipamiento: Equipamiento,
        autorizado_por: Personal | None,
        encargado: Personal | None,
        observaciones: str,
    ) -> Afectacion:
        """Afecta un ítem individual serializado (Fusil, Mira, Casco, Placa)."""
        if equipamiento.estado != Equipamiento.EstadoEquipamiento.DISPONIBLE:
            raise ValidationError(
                f"El equipamiento '{equipamiento}' no está disponible "
                f"(estado actual: {equipamiento.estado})."
            )

        existe_afectacion_activa = Afectacion.objects.filter(
            equipamiento=equipamiento, estado=Afectacion.EstadoAfectacion.ACTIVA
        ).exists()
        if existe_afectacion_activa:
            raise ValidationError(
                f"El equipamiento '{equipamiento}' ya posee una afectación activa."
            )

        equipamiento.estado = Equipamiento.EstadoEquipamiento.ASIGNADO
        equipamiento.save(update_fields=["estado", "actualizado_en"])

        try:
            return Afectacion.objects.create(
                personal=personal,
                equipamiento=equipamiento,
                autorizado_por=autorizado_por,
                encargado=encargado,
                cantidad=1,
                estado=Afectacion.EstadoAfectacion.ACTIVA,
                observaciones=observaciones,
            )
        except IntegrityError as exc:
            # Última línea de defensa: el constraint de BD
            # (uq_afectacion_activa_unica_por_equipamiento) detectó una
            # afectación activa concurrente que la validación previa no vio.
            raise ValidationError(
                f"El equipamiento '{equipamiento}' fue afectado por otra "
                "operación simultánea. Intente nuevamente."
            ) from exc

    @staticmethod
    def _afectar_item_sin_serie(
        personal: Personal,
        equipamiento: Equipamiento,
        autorizado_por: Personal | None,
        encargado: Personal | None,
        cantidad: int,
        observaciones: str,
    ) -> Afectacion:
        """Afecta una cantidad de un lote sin serie (Linternas Tácticas)."""
        if cantidad <= 0:
            raise ValidationError("La cantidad afectada debe ser mayor a cero.")

        stock_actual = equipamiento.stock_disponible or 0
        if stock_actual < cantidad:
            raise ValidationError(
                f"Stock insuficiente en el lote '{equipamiento}'. "
                f"Disponible: {stock_actual}, solicitado: {cantidad}."
            )

        equipamiento.stock_disponible = stock_actual - cantidad
        equipamiento.save(update_fields=["stock_disponible", "actualizado_en"])

        return Afectacion.objects.create(
            personal=personal,
            equipamiento=equipamiento,
            autorizado_por=autorizado_por,
            encargado=encargado,
            cantidad=cantidad,
            estado=Afectacion.EstadoAfectacion.ACTIVA,
            observaciones=observaciones,
        )

    # ------------------------------------------------------------------
    # Afectación de dotación completa (kit): Fusil + Casco + Placas + Mira
    # ------------------------------------------------------------------
    @staticmethod
    @transaction.atomic
    def afectar_kit_completo(data: SolicitudKitDTO) -> list[Afectacion]:
        """
        Afecta una dotación completa (varios ítems distintos) a un mismo
        efectivo en una única operación atómica. Ejemplo típico OPERADORES ESPECIALES:
        Casco Balístico + Fusil + Placas Balísticas + Mira Holográfica.

        Si CUALQUIER ítem del kit falla su validación (no disponible, ya
        asignado, stock insuficiente, etc.), se revierte la afectación
        completa: el efectivo no queda con equipamiento parcial.

        Args:
            data: DTO con el efectivo y la lista de ítems a afectar.

        Returns:
            Lista de las `Afectacion` creadas (una por cada ítem del kit).

        Raises:
            ValidationError: Si el kit está vacío, contiene ítems duplicados,
                o cualquier ítem individual falla su validación de negocio.
        """
        if not data.items:
            raise ValidationError("El kit debe contener al menos un ítem.")

        ids_solicitados = [item.equipamiento_id for item in data.items]
        if len(ids_solicitados) != len(set(ids_solicitados)):
            raise ValidationError("El kit contiene ítems de equipamiento duplicados.")

        afectaciones_creadas: list[Afectacion] = []

        for item in data.items:
            solicitud_individual = SolicitudAfectacionDTO(
                personal_id=data.personal_id,
                equipamiento_id=item.equipamiento_id,
                autorizado_por_id=data.autorizado_por_id,
                encargado_id=data.encargado_id,
                cantidad=item.cantidad,
                observaciones=data.observaciones,
                registrar_novedad=data.registrar_novedad,
            )
            # Reutiliza toda la validación ya probada de afectar_equipamiento;
            # si falla, la excepción propaga y @transaction.atomic revierte
            # TODAS las afectaciones ya creadas en este mismo kit.
            afectacion = AfectacionService.afectar_equipamiento(solicitud_individual)
            afectaciones_creadas.append(afectacion)

        return afectaciones_creadas

    # ------------------------------------------------------------------
    # Devolución
    # ------------------------------------------------------------------
    @staticmethod
    @transaction.atomic
    def procesar_devolucion(data: DevolucionDTO) -> Afectacion:
        """
        Procesa la devolución de una afectación previamente activa,
        liberando o reponiendo el equipamiento según corresponda.

        Reglas de negocio:
        - Solo se puede devolver una afectación en estado ACTIVA.
        - Ítems con serie:
            * BUEN_ESTADO  -> Equipamiento vuelve a DISPONIBLE.
            * DANADO       -> Equipamiento pasa a MANTENIMIENTO.
            * EXTRAVIADO   -> Equipamiento pasa a BAJA; Afectacion queda EXTRAVIADA.
        - Ítems sin serie (Linternas):
            * BUEN_ESTADO  -> se repone `cantidad` al stock del lote.
            * DANADO / EXTRAVIADO -> NO se repone el stock (se considera baja parcial).

        Args:
            data: DTO con el id de la afectación y el estado de devolución.

        Returns:
            La instancia de `Afectacion` actualizada.

        Raises:
            ValidationError: Si la afectación no existe o no está ACTIVA.
        """
        try:
            afectacion = (
                Afectacion.objects.select_for_update()
                .select_related("equipamiento")
                .get(pk=data.afectacion_id)
            )
        except Afectacion.DoesNotExist as exc:
            raise ValidationError(
                f"No existe afectación con id={data.afectacion_id}."
            ) from exc

        if afectacion.estado != Afectacion.EstadoAfectacion.ACTIVA:
            raise ValidationError(
                f"La afectación #{afectacion.pk} no se encuentra ACTIVA "
                f"(estado actual: {afectacion.estado})."
            )

        equipamiento = afectacion.equipamiento

        if equipamiento.numero_serie:
            AfectacionService._devolver_item_con_serie(
                equipamiento, data.estado_devolucion
            )
        else:
            AfectacionService._devolver_item_sin_serie(
                equipamiento, afectacion.cantidad, data.estado_devolucion
            )

        afectacion.estado = (
            Afectacion.EstadoAfectacion.EXTRAVIADA
            if data.estado_devolucion == Afectacion.EstadoDevolucion.EXTRAVIADO
            else Afectacion.EstadoAfectacion.DEVUELTA
        )
        afectacion.estado_devolucion = data.estado_devolucion
        afectacion.fecha_devolucion = timezone.now()
        if data.observaciones:
            afectacion.observaciones = (
                f"{afectacion.observaciones}\n[Devolución] {data.observaciones}".strip()
            )
        afectacion.save(
            update_fields=[
                "estado",
                "estado_devolucion",
                "fecha_devolucion",
                "observaciones",
            ]
        )

        return afectacion

    # ------------------------------------------------------------------
    # Edición y eliminación de afectaciones (CRUD admin / API)
    # ------------------------------------------------------------------
    @staticmethod
    @transaction.atomic
    def actualizar_afectacion(data: ActualizarAfectacionDTO) -> Afectacion:
        """
        Edita una afectación existente de forma segura.

        - Solo permite cambiar `personal`, `cantidad` y `observaciones`.
        - `personal`/`cantidad` se aceptan únicamente si la afectación
          está ACTIVA (históricos DEVUELTOS/EXTRAVIADOS son inmutables).
        - Al cambiar la `cantidad` de un ítem sin serie se ajusta el stock
          del lote (se devuelve la diferencia o se descuenta lo adicional).
        """
        try:
            afectacion = (
                Afectacion.objects.select_for_update()
                .select_related("equipamiento")
                .get(pk=data.afectacion_id)
            )
        except Afectacion.DoesNotExist as exc:
            raise ValidationError(
                f"No existe afectación con id={data.afectacion_id}."
            ) from exc

        cambios: dict = {}

        if data.observaciones is not None:
            cambios["observaciones"] = data.observaciones.strip()

        if afectacion.estado != Afectacion.EstadoAfectacion.ACTIVA:
            # Históricos: solo permitimos ajustar observaciones.
            if data.personal_id is not None or data.cantidad is not None:
                raise ValidationError(
                    "Solo se pueden editar las observaciones de una afectación "
                    "que ya fue devuelta o marcada como extraviada."
                )
            if cambios:
                Afectacion.objects.filter(pk=afectacion.pk).update(**cambios)
                afectacion.refresh_from_db()
            return afectacion

        # ── Afectación ACTIVA: sí se puede reasignar / ajustar ──
        if data.personal_id is not None and data.personal_id != afectacion.personal_id:
            nuevo_personal = AfectacionService._obtener_personal_apto(data.personal_id)
            cambios["personal"] = nuevo_personal

        equipamiento = afectacion.equipamiento
        if data.cantidad is not None and data.cantidad != afectacion.cantidad:
            if equipamiento.numero_serie:
                raise ValidationError(
                    "Los ítems con número de serie se afectan de a uno "
                    "(cantidad siempre 1)."
                )
            if data.cantidad <= 0:
                raise ValidationError("La cantidad debe ser mayor a cero.")

            stock_actual = equipamiento.stock_disponible or 0
            diferencia = data.cantidad - afectacion.cantidad
            if diferencia > stock_actual:
                raise ValidationError(
                    f"Stock insuficiente en el lote '{equipamiento}'. "
                    f"Disponible: {stock_actual}, faltan: {diferencia}."
                )
            equipamiento.stock_disponible = stock_actual - diferencia
            equipamiento.save(update_fields=["stock_disponible", "actualizado_en"])
            cambios["cantidad"] = data.cantidad

        if cambios:
            Afectacion.objects.filter(pk=afectacion.pk).update(**cambios)
            afectacion.refresh_from_db()

        return afectacion

    @staticmethod
    @transaction.atomic
    def eliminar_afectacion(afectacion_id: int) -> None:
        """
        Elimina una afectación y, si estaba ACTIVA, libera el equipamiento
        (el ítem serializado vuelve a DISPONIBLE; el lote repone su stock).
        """
        try:
            afectacion = (
                Afectacion.objects.select_for_update()
                .select_related("equipamiento")
                .get(pk=afectacion_id)
            )
        except Afectacion.DoesNotExist as exc:
            raise ValidationError(
                f"No existe afectación con id={afectacion_id}."
            ) from exc

        if afectacion.estado == Afectacion.EstadoAfectacion.ACTIVA:
            equipamiento = afectacion.equipamiento
            if equipamiento.numero_serie:
                equipamiento.estado = Equipamiento.EstadoEquipamiento.DISPONIBLE
                equipamiento.save(update_fields=["estado", "actualizado_en"])
            else:
                equipamiento.stock_disponible = (
                    (equipamiento.stock_disponible or 0) + afectacion.cantidad
                )
                equipamiento.save(
                    update_fields=["stock_disponible", "actualizado_en"]
                )

        afectacion.delete()

    @staticmethod
    def _devolver_item_con_serie(
        equipamiento: Equipamiento, estado_devolucion: str
    ) -> None:
        """Actualiza el estado de un Equipamiento serializado tras su devolución."""
        nuevo_estado_map = {
            Afectacion.EstadoDevolucion.BUEN_ESTADO: Equipamiento.EstadoEquipamiento.DISPONIBLE,
            Afectacion.EstadoDevolucion.DANADO: Equipamiento.EstadoEquipamiento.MANTENIMIENTO,
            Afectacion.EstadoDevolucion.EXTRAVIADO: Equipamiento.EstadoEquipamiento.BAJA,
        }
        equipamiento.estado = nuevo_estado_map[estado_devolucion]
        equipamiento.save(update_fields=["estado", "actualizado_en"])

    @staticmethod
    def _devolver_item_sin_serie(
        equipamiento: Equipamiento, cantidad: int, estado_devolucion: str
    ) -> None:
        """Repone stock de un lote sin serie únicamente si vuelve en buen estado."""
        if estado_devolucion == Afectacion.EstadoDevolucion.BUEN_ESTADO:
            equipamiento.stock_disponible = (equipamiento.stock_disponible or 0) + cantidad
            equipamiento.save(update_fields=["stock_disponible", "actualizado_en"])
        # DANADO o EXTRAVIADO: no se repone stock; se considera consumido/baja.

    # ------------------------------------------------------------------
    # Consultas de apoyo
    # ------------------------------------------------------------------
    @staticmethod
    def listar_afectaciones_de_personal(
        personal_id: int, estado: str | None = None
    ) -> list[Afectacion]:
        """
        Afectaciones de un efectivo, opcionalmente filtradas por estado.

        `estado=None` o `"TODOS"` devuelve activas e históricas (lo que la ficha
        de personal muestra para revisar los cambios de servicio); cualquier otro
        valor filtra por ese estado.
        """
        qs = Afectacion.objects.filter(personal_id=personal_id)
        if estado and estado.upper() != "TODOS":
            qs = qs.filter(estado=estado)
        return list(
            qs.select_related(
                "equipamiento", "equipamiento__tipo", "autorizado_por", "encargado"
            ).order_by("-fecha_afectacion", "-id")
        )

    @staticmethod
    def listar_afectaciones_activas_de_personal(personal_id: int) -> list[Afectacion]:
        """
        Retorna el listado de afectaciones ACTIVAS de un efectivo específico
        (útil para su ficha de cargo/responsabilidad de armamento).
        """
        return AfectacionService.listar_afectaciones_de_personal(
            personal_id, Afectacion.EstadoAfectacion.ACTIVA
        )

    @staticmethod
    def obtener_historial_de_equipamiento(equipamiento_id: int) -> list[Afectacion]:
        """
        Retorna el historial completo de afectaciones (activas e históricas)
        de una unidad/lote de equipamiento específico.
        """
        return list(
            Afectacion.objects.filter(equipamiento_id=equipamiento_id)
            .select_related("personal")
            .order_by("-fecha_afectacion")
        )

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------
    @staticmethod
    def _obtener_personal_apto(personal_id: int) -> Personal:
        """Obtiene un `Personal` y valida que esté apto para recibir afectaciones."""
        try:
            personal = Personal.objects.get(pk=personal_id)
        except Personal.DoesNotExist as exc:
            raise ValidationError(
                f"No existe personal con id={personal_id}."
            ) from exc

        if not PersonalService.validar_apto_para_servicio(personal):
            raise ValidationError(
                f"El efectivo '{personal.cip}' se encuentra en estado "
                f"'{personal.estado}' y no es apto para recibir afectaciones."
            )
        return personal

    @staticmethod
    def _obtener_autorizador(autorizado_por_id: int) -> Personal:
        """Obtiene al efectivo responsable que autoriza la afectación."""
        try:
            return Personal.objects.get(pk=autorizado_por_id)
        except Personal.DoesNotExist as exc:
            raise ValidationError(
                f"No existe personal autorizador con id={autorizado_por_id}."
            ) from exc


# ======================================================================
# Reporte unificado de cargo (fusil + mira + casco + placas + linternas)
# ======================================================================
@dataclass(frozen=True)
class ItemFichaCargo:
    """Representa una línea unificada de la ficha de cargo de un efectivo."""

    afectacion_id: int
    tipo_equipamiento: str
    modelo: str
    numero_serie: str | None
    cantidad: int
    fecha_afectacion: datetime
    autorizado_por: str | None
    observaciones: str
    marca: str | None = None
    lote_codigo: str | None = None
    autorizado_grado: str | None = None
    autorizado_cip: str | None = None
    autorizado_nombres: str | None = None
    autorizado_apellidos: str | None = None
    encargado_grado: str | None = None
    encargado_cip: str | None = None
    encargado_nombres: str | None = None
    encargado_apellidos: str | None = None


@dataclass(frozen=True)
class FichaCargoPersonal:
    """Ficha de cargo completa: datos del efectivo + todo su equipamiento afectado."""

    personal_id: int
    cip: str
    dni: str
    nombres: str
    apellidos: str
    grado: str
    categoria: str
    estado: str
    items: list[ItemFichaCargo]
    autorizado_grado: str | None = None
    autorizado_cip: str | None = None
    autorizado_nombres: str | None = None
    autorizado_apellidos: str | None = None
    encargado_grado: str | None = None
    encargado_cip: str | None = None
    encargado_nombres: str | None = None
    encargado_apellidos: str | None = None

    @property
    def total_items(self) -> int:
        return len(self.items)


class ReporteAfectacionService:
    """
    Servicio encargado de construir reportes/fichas unificadas de cargo
    de armamento y equipamiento, independientemente del tipo de ítem
    (Fusil, Mira, Casco, Placas o Linternas).
    """

    @staticmethod
    def obtener_ficha_cargo(personal_id) -> FichaCargoPersonal:
        """
        Construye la ficha de cargo unificada de UN SOLO efectivo extrayendo
        sus datos personales y sus afectaciones ACTIVAS desde la base de datos.
        """
        from apps.personal.models import Personal
        from apps.afectaciones.models import Afectacion

        # 1. Buscamos al militar en la base de datos
        personal = Personal.objects.get(id=personal_id)

        # 2. Buscamos todas sus afectaciones que estén en estado 'ACTIVA'
        afectaciones_activas = Afectacion.objects.filter(
            personal_id=personal_id,
            estado=Afectacion.EstadoAfectacion.ACTIVA,
        ).select_related(
            "equipamiento", "equipamiento__tipo", "autorizado_por", "encargado"
        )

        # 3. Mapeamos las afectaciones reales a las líneas de la ficha
        items_asignados: list[ItemFichaCargo] = []
        autorizado_ficha_grado: str | None = None
        autorizado_ficha_cip: str | None = None
        autorizado_ficha_nombres: str | None = None
        autorizado_ficha_apellidos: str | None = None
        encargado_ficha_grado: str | None = None
        encargado_ficha_cip: str | None = None
        encargado_ficha_nombres: str | None = None
        encargado_ficha_apellidos: str | None = None
        for afec in afectaciones_activas:
            autorizador = "Sistema"
            if afec.autorizado_por:
                autorizador = (
                    f"{afec.autorizado_por.grado} {afec.autorizado_por.apellidos}"
                )
                if autorizado_ficha_cip is None:
                    autorizado_ficha_grado = afec.autorizado_por.grado
                    autorizado_ficha_cip = afec.autorizado_por.cip
                    autorizado_ficha_nombres = afec.autorizado_por.nombres
                    autorizado_ficha_apellidos = afec.autorizado_por.apellidos

            if afec.encargado and encargado_ficha_cip is None:
                encargado_ficha_grado = afec.encargado.grado
                encargado_ficha_cip = afec.encargado.cip
                encargado_ficha_nombres = afec.encargado.nombres
                encargado_ficha_apellidos = afec.encargado.apellidos

            tipo_nombre = "Equipamiento"
            if afec.equipamiento.tipo_id:
                tipo_nombre = afec.equipamiento.tipo.nombre

            items_asignados.append(
                ItemFichaCargo(
                    afectacion_id=afec.id,
                    tipo_equipamiento=tipo_nombre,
                    modelo=afec.equipamiento.modelo or "Estándar",
                    marca=afec.equipamiento.marca or "",
                    numero_serie=afec.equipamiento.numero_serie,
                    cantidad=afec.cantidad,
                    fecha_afectacion=(
                        afec.fecha_afectacion or timezone.now()
                    ),
                    autorizado_por=autorizador,
                    observaciones=afec.observaciones or "",
                    lote_codigo=afec.equipamiento.lote_codigo,
                    autorizado_grado=(
                        afec.autorizado_por.grado if afec.autorizado_por else None
                    ),
                    autorizado_cip=(
                        afec.autorizado_por.cip if afec.autorizado_por else None
                    ),
                    autorizado_nombres=(
                        afec.autorizado_por.nombres if afec.autorizado_por else None
                    ),
                    autorizado_apellidos=(
                        afec.autorizado_por.apellidos if afec.autorizado_por else None
                    ),
                    encargado_grado=(
                        afec.encargado.grado if afec.encargado else None
                    ),
                    encargado_cip=(
                        afec.encargado.cip if afec.encargado else None
                    ),
                    encargado_nombres=(
                        afec.encargado.nombres if afec.encargado else None
                    ),
                    encargado_apellidos=(
                        afec.encargado.apellidos if afec.encargado else None
                    ),
                )
            )

        # 4. Entregamos la ficha con los datos acoplados al dataclass
        return FichaCargoPersonal(
            personal_id=personal.id,
            cip=personal.cip,
            dni=personal.dni,
            nombres=personal.nombres,
            apellidos=personal.apellidos,
            grado=str(personal.grado),
            categoria=str(personal.categoria),
            estado=personal.estado,
            items=items_asignados,
            autorizado_grado=autorizado_ficha_grado,
            autorizado_cip=autorizado_ficha_cip,
            autorizado_nombres=autorizado_ficha_nombres,
            autorizado_apellidos=autorizado_ficha_apellidos,
            encargado_grado=encargado_ficha_grado,
            encargado_cip=encargado_ficha_cip,
            encargado_nombres=encargado_ficha_nombres,
            encargado_apellidos=encargado_ficha_apellidos,
        )

    @staticmethod
    def obtener_fichas_cargo_por_ids(personal_ids: list[int]) -> list[FichaCargoPersonal]:
        """
        Construye la ficha de cargo unificada de un GRUPO específico de
        efectivos (ej. los seleccionados manualmente en el admin), útil
        cuando se solicita el reporte de varios policías puntuales y no
        de todo el batallón.

        Args:
            personal_ids: Lista de PKs de `Personal` a incluir en el reporte.

        Returns:
            Lista de `FichaCargoPersonal`, una por cada efectivo solicitado.

        Raises:
            ValidationError: Si la lista de ids está vacía.
        """
        if not personal_ids:
            raise ValidationError("Debe seleccionar al menos un efectivo.")

        return [
            ReporteAfectacionService.obtener_ficha_cargo(pid) for pid in personal_ids
        ]

    @staticmethod
    def obtener_fichas_cargo_todo_el_personal() -> list[FichaCargoPersonal]:
        """
        Construye la ficha de cargo unificada de TODO el personal ACTIVO,
        útil para el reporte general de dotación de la Sección OPERADORES ESPECIALES.

        Returns:
            Lista de `FichaCargoPersonal`, una por cada efectivo activo.
        """
        ids_personal = Personal.objects.filter(
            estado=Personal.EstadoOperativo.ACTIVO
        ).values_list("id", flat=True)

        return [
            ReporteAfectacionService.obtener_ficha_cargo(pid) for pid in ids_personal
        ]