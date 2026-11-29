"""
Capa de servicios para la aplicación `personal`.

Toda la lógica de negocio referente al registro y validación operativa
del efectivo policial reside aquí. Modelos y (futuras) vistas permanecen
libres de reglas de negocio.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone

from apps.personal.models import (
    Categoria, Grado, Personal, RetiroPersonal, RetiroPersonalItem,
)


@dataclass(frozen=True)
class RegistroPersonalDTO:
    """Estructura de datos de entrada para el registro de un nuevo efectivo."""

    cip: str
    dni: str
    nombres: str
    apellidos: str
    categoria_id: int
    grado_id: int
    huella_digital_id: str | None = None
    estado: str = Personal.EstadoOperativo.ACTIVO


@dataclass(frozen=True)
class ActualizarPersonalDTO:
    """Estructura de datos de entrada para editar un efectivo existente."""

    personal_id: int
    cip: str | None = None
    dni: str | None = None
    nombres: str | None = None
    apellidos: str | None = None
    categoria_id: int | None = None
    grado_id: int | None = None
    estado: str | None = None
    huella_digital_id: str | None = None


class PersonalService:
    """Servicio encargado de las operaciones de negocio sobre `Personal`."""

    @staticmethod
    @transaction.atomic
    def registrar_personal(data: RegistroPersonalDTO) -> Personal:
        """
        Registra un nuevo efectivo policial en el sistema.

        Reglas de negocio aplicadas:
        - CIP y DNI deben ser únicos (validado también a nivel de BD).
        - La Categoria y el Grado deben existir y ser coherentes entre sí
          (el Grado debe pertenecer a la Categoria indicada).

        Args:
            data: DTO con los datos necesarios para el registro.

        Returns:
            La instancia de `Personal` creada.

        Raises:
            ValidationError: Si la categoría/grado no existen, si el grado
                no pertenece a la categoría, o si CIP/DNI ya están registrados.
        """
        try:
            categoria = Categoria.objects.get(pk=data.categoria_id)
        except Categoria.DoesNotExist as exc:
            raise ValidationError(
                f"La categoría con id={data.categoria_id} no existe."
            ) from exc

        try:
            grado = Grado.objects.get(pk=data.grado_id)
        except Grado.DoesNotExist as exc:
            raise ValidationError(
                f"El grado con id={data.grado_id} no existe."
            ) from exc

        if grado.categoria_id != categoria.id:
            raise ValidationError(
                f"El grado '{grado.nombre}' no pertenece a la categoría "
                f"'{categoria.nombre}'."
            )

        if Personal.objects.filter(cip=data.cip).exists():
            raise ValidationError(f"Ya existe personal registrado con CIP={data.cip}.")

        if Personal.objects.filter(dni=data.dni).exists():
            raise ValidationError(f"Ya existe personal registrado con DNI={data.dni}.")

        personal = Personal.objects.create(
            cip=data.cip,
            dni=data.dni,
            nombres=data.nombres,
            apellidos=data.apellidos,
            categoria=categoria,
            grado=grado,
            estado=data.estado,
            huella_digital_id=data.huella_digital_id,
        )
        return personal

    @staticmethod
    def validar_apto_para_servicio(personal: Personal) -> bool:
        """
        Determina si un efectivo se encuentra apto para recibir una
        asignación de armamento/equipamiento (usado por FASE 3).

        Regla de negocio:
        - Solo el personal en estado ACTIVO es apto para el servicio.
        - Personal en DISPONIBILIDAD o INACTIVO no puede recibir afectaciones.

        Args:
            personal: Instancia de `Personal` a validar.

        Returns:
            True si el efectivo está apto para el servicio, False en caso contrario.
        """
        return personal.estado == Personal.EstadoOperativo.ACTIVO

    @staticmethod
    @transaction.atomic
    def actualizar_personal(data: ActualizarPersonalDTO) -> Personal:
        """
        Edita los datos de un efectivo existente.

        Reglas de negocio aplicadas:
        - CIP y DNI deben ser únicos (excluyendo al propio efectivo).
        - La Categoria y el Grado deben existir y ser coherentes entre sí.
        """
        try:
            personal = Personal.objects.select_for_update().get(pk=data.personal_id)
        except Personal.DoesNotExist as exc:
            raise ValidationError(
                f"No existe personal con id={data.personal_id}."
            ) from exc

        cambios: dict = {}

        if data.cip is not None and data.cip != personal.cip:
            if Personal.objects.filter(cip=data.cip).exclude(pk=personal.pk).exists():
                raise ValidationError(f"Ya existe personal registrado con CIP={data.cip}.")
            cambios["cip"] = data.cip

        if data.dni is not None and data.dni != personal.dni:
            if Personal.objects.filter(dni=data.dni).exclude(pk=personal.pk).exists():
                raise ValidationError(f"Ya existe personal registrado con DNI={data.dni}.")
            cambios["dni"] = data.dni

        if data.nombres is not None:
            cambios["nombres"] = data.nombres
        if data.apellidos is not None:
            cambios["apellidos"] = data.apellidos
        if data.estado is not None:
            cambios["estado"] = data.estado

        if data.categoria_id is not None or data.grado_id is not None:
            categoria_id = data.categoria_id or personal.categoria_id
            grado_id = data.grado_id or personal.grado_id
            try:
                categoria = Categoria.objects.get(pk=categoria_id)
            except Categoria.DoesNotExist as exc:
                raise ValidationError(
                    f"La categoría con id={categoria_id} no existe."
                ) from exc
            try:
                grado = Grado.objects.get(pk=grado_id)
            except Grado.DoesNotExist as exc:
                raise ValidationError(
                    f"El grado con id={grado_id} no existe."
                ) from exc
            if grado.categoria_id != categoria.id:
                raise ValidationError(
                    f"El grado '{grado.nombre}' no pertenece a la categoría "
                    f"'{categoria.nombre}'."
                )
            cambios["categoria"] = categoria
            cambios["grado"] = grado

        if data.huella_digital_id is not None:
            cambios["huella_digital_id"] = data.huella_digital_id or None

        if cambios:
            for campo, valor in cambios.items():
                setattr(personal, campo, valor)
            personal.save()
            personal.refresh_from_db()

        return personal

    @staticmethod
    def eliminar_personal(personal_id: int) -> None:
        """
        Elimina un efectivo. Si tiene afectaciones (históricas o activas)
        la eliminación se bloquea por integridad referencial (PROTECT).
        """
        try:
            personal = Personal.objects.get(pk=personal_id)
        except Personal.DoesNotExist as exc:
            raise ValidationError(f"No existe personal con id={personal_id}.") from exc

        from apps.afectaciones.models import Afectacion

        if Afectacion.objects.filter(personal=personal).exists():
            raise ValidationError(
                f"No se puede eliminar al efectivo CIP {personal.cip}: "
                "tiene afectaciones de equipamiento registradas. "
                "Primero elimínelas o devuélvalas."
            )

        personal.delete()

    @staticmethod
    def obtener_personal_activo() -> list[Personal]:
        """
        Retorna el listado de personal actualmente en estado ACTIVO.

        Returns:
            Lista de instancias `Personal` con estado ACTIVO.
        """
        return list(
            Personal.objects.filter(estado=Personal.EstadoOperativo.ACTIVO)
        )

    # ══════════════════════════════════════════════════════════════════
    # NOVEDADES / CONTROL DE REGULARIZACIÓN (7 días)
    # ══════════════════════════════════════════════════════════════════
    PLAZO_REGULARIZACION_DIAS = 7
    PLAZO_REGULARIZACION_HORAS = PLAZO_REGULARIZACION_DIAS * 24

    @staticmethod
    def tiempo_legible(horas: float) -> str:
        """Convierte un remanente en horas a texto legible ('6d 3h', '2h 15m')."""
        horas = float(horas)
        vencido = horas < 0
        horas = abs(horas)
        dias = int(horas // 24)
        resto = horas - dias * 24
        if dias > 0:
            cuerpo = f"{dias}d {int(resto)}h"
        elif resto >= 1:
            cuerpo = f"{int(resto)}h"
        else:
            cuerpo = f"{int(resto * 60)}m"
        return f"Vencido hace {cuerpo}" if vencido else cuerpo

    @staticmethod
    @transaction.atomic
    def registrar_novedad(personal: Personal, motivo: str = "") -> Personal:
        """
        Marca a un efectivo con novedad/faltante pendiente e inicia el
        cronómetro de regularización de 7 días.

        El cronómetro NO se reinicia si ya había una novedad abierta: la
        ventana de 7 días corre desde la primera notificación, que es lo que
        permite medir el tiempo real de regularización.
        """
        if not personal.tiene_novedad_pendiente or not personal.fecha_inicio_novedad:
            personal.tiene_novedad_pendiente = True
            personal.fecha_inicio_novedad = timezone.now()
            personal.save(update_fields=["tiene_novedad_pendiente", "fecha_inicio_novedad"])
        return personal

    @staticmethod
    @transaction.atomic
    def regularizar_novedad(personal_id: int) -> Personal:
        """Cierra la novedad de un efectivo y detiene el cronómetro de 7 días."""
        try:
            personal = Personal.objects.get(pk=personal_id)
        except Personal.DoesNotExist as exc:
            raise ValidationError(f"No existe personal con id={personal_id}.") from exc

        if not personal.tiene_novedad_pendiente:
            raise ValidationError(
                f"El efectivo CIP {personal.cip} no tiene ninguna novedad pendiente."
            )

        personal.tiene_novedad_pendiente = False
        personal.fecha_inicio_novedad = None
        personal.save(update_fields=["tiene_novedad_pendiente", "fecha_inicio_novedad"])
        return personal

    @staticmethod
    def listar_novedades() -> list[dict]:
        """
        Retorna las novedades abiertas con su estado de regularización.

        Se contemplan dos orígenes, ambos vivos a la vez:

        1. Texto escrito en `Afectacion.observaciones` (lo que se reportaba
           antes de existir la pantalla de Novedades).
        2. Faltantes detectados al internar (`NovedadInternamiento`): munición,
           accesorios o equipo incompleto.

        Se listan TODOS los pendientes de cada efectivo, no solo el más
        reciente: si a alguien le faltan tres cosas, tiene que ver las tres.
        """
        from apps.afectaciones.models import Afectacion
        from apps.operaciones.models import NovedadInternamiento
        from apps.operaciones.services import NovedadInternamientoService

        ahora = timezone.now()
        plazo = timedelta(hours=PersonalService.PLAZO_REGULARIZACION_HORAS)

        personal_con_novedad = (
            Personal.objects.filter(tiene_novedad_pendiente=True)
            .select_related("grado", "categoria")
            .prefetch_related(
                Prefetch(
                    "afectaciones",
                    queryset=(
                        Afectacion.objects.filter(
                            estado=Afectacion.EstadoAfectacion.ACTIVA
                        )
                        .select_related("equipamiento")
                        .order_by("-fecha_afectacion")
                    ),
                    to_attr="afectaciones_activas",
                )
            )
        )

        personas = list(personal_con_novedad)
        faltantes = NovedadInternamientoService.pendientes_por_personal(
            [p.id for p in personas]
        )

        novedades: list[dict] = []
        for persona in personas:
            # Faltantes estructurados detectados al internar.
            sus_faltantes = faltantes.get(persona.id, [])
            lineas_faltantes = [
                NovedadInternamientoService._texto_faltante(n) for n in sus_faltantes
            ]

            # Texto libre en las afectaciones activas: se listan todos, no solo
            # el más reciente, para que no se pierdan pendientes.
            lineas_obs: list[str] = []
            equipamiento = ""
            for af in persona.afectaciones_activas:
                texto = (af.observaciones or "").strip()
                if texto and texto not in lineas_obs:
                    lineas_obs.append(texto)
                    if not equipamiento:
                        equipamiento = str(af.equipamiento)

            if not lineas_faltantes and not lineas_obs:
                # Marcado como novedad sin detalle: igual se muestra, para que
                # el área técnica lo tome y complete.
                detalle = "Novedad reportada sin detalle. Requiere verificación."
            else:
                detalle = " | ".join(lineas_faltantes + lineas_obs)

            if not equipamiento and sus_faltantes:
                equipo_faltante = sus_faltantes[0].equipamiento
                if equipo_faltante is not None:
                    equipamiento = str(equipo_faltante)

            inicio = persona.fecha_inicio_novedad
            if inicio is None:
                # Novedad marcada sin fecha: se trata como iniciada ahora.
                inicio = ahora
            transcurridas = (ahora - inicio).total_seconds() / 3600
            restante = plazo.total_seconds() / 3600 - transcurridas

            novedades.append(
                {
                    "id": persona.id,
                    "cip": persona.cip,
                    "nombres": persona.nombres,
                    "apellidos": persona.apellidos,
                    "grado_nombre": persona.grado.nombre if persona.grado else "",
                    "categoria_nombre": persona.categoria.nombre if persona.categoria else "",
                    "estado": persona.estado,
                    "fecha_inicio_novedad": inicio,
                    "plazo_dias": PersonalService.PLAZO_REGULARIZACION_DIAS,
                    "plazo_horas": PersonalService.PLAZO_REGULARIZACION_HORAS,
                    "horas_transcurridas": round(max(transcurridas, 0.0), 1),
                    "horas_restantes": round(restante, 1),
                    "dias_restantes": round(restante / 24, 2),
                    "tiempo_restante_legible": PersonalService.tiempo_legible(restante),
                    "fecha_limite_regularizacion": inicio + plazo,
                    "vencido": restante < 0,
                    "observacion": detalle,
                    "equipamiento": equipamiento,
                    "afectacion_id": (
                        persona.afectaciones_activas[0].id
                        if persona.afectaciones_activas
                        else (sus_faltantes[0].afectacion_id if sus_faltantes else None)
                    ),
                    "tiene_afectaciones_activas": bool(persona.afectaciones_activas),
                    # Detalle estructurado: la UI puede pintar los faltantes
                    # uno por uno en vez de un texto corrido.
                    "faltantes": [
                        {
                            "id": n.id,
                            "tipo": n.tipo,
                            "tipo_label": n.get_tipo_display(),
                            "descripcion": n.descripcion,
                            "cantidad": n.cantidad,
                            "equipamiento": str(n.equipamiento) if n.equipamiento else "",
                            "fecha_deteccion": n.fecha_deteccion,
                            "internamiento_id": n.internamiento_id,
                        }
                        for n in sus_faltantes
                    ],
                    # Los dos desgloses por separado, para que la pantalla pueda
                    # listar los faltantes uno a uno sin repetir el texto libre.
                    "detalle_faltantes": lineas_faltantes,
                    "observaciones_afectaciones": lineas_obs,
                }
            )

        # Lo vencido primero, luego lo más antiguo: es la cola de trabajo.
        novedades.sort(key=lambda n: (not n["vencido"], -n["horas_transcurridas"]))
        return novedades


# ======================================================================
# ACTA DE COMPROMISO DE REGULARIZACIÓN
# ======================================================================
class ActaCompromisoService:
    """
    Emite, consulta y firma las actas de compromiso de regularización.

    Un acta es un documento con dos respaldos: el PDF que firman los efectivos
    y el registro en base de datos (ActaCompromiso + Participantes). El
    servicio congela en la BD lo que cada efectivo debe al momento de la
    emisión, para que el documento conserve su valor histórico aunque después
    regularice.

    Quién debe firmar (criterio por defecto, el mismo para la vista previa y
    para la emisión):
        - tiene una novedad/faltante abierto, o
        - tiene una devolución vencida (alerta AFECTACION_VENCIDA sin resolver).

    El equipo que está en uso dentro del plazo NO obliga a firmar: solo se
    incluye si la persona fue seleccionada explícitamente. Si se pasan ids
    concretos, se respeta esa lista.
    """

    # ── Emisión ─────────────────────────────────────────────────────
    @staticmethod
    @transaction.atomic
    def emitir(
        personal_ids: list[int],
        plazo_dias: int | None = None,
        motivo: str = "",
        lugar: str = "Lima",
        generado_por: Personal | None = None,
        encargado: Personal | None = None,
    ) -> "ActaCompromiso":
        """
        Emite un acta de compromiso para los efectivos indicados y guarda la
        copia digital (con snapshot) en la base de datos.

        Solo entran al acta quienes tengan algo que regularizar: novedad/faltante
        abierto o devolución vencida. Si se pasa un efectivo sin nada pendiente
        se omite del acta (no se le hace firmar en balde).

        Args:
            personal_ids: Ids de los efectivos a convocar. Vacío = todos los que
                tengan novedades o devoluciones pendientes.
            plazo_dias: Días de compromiso. Por defecto 7.
            motivo: Texto de la cabecera del acta.
            lugar: Lugar de emisión.
            generado_por: Usuario que emite desde el sistema (auditoría).
            encargado: Encargado que constata la falta y concede el plazo. Si no
                se indica, se toma el encargado de la afectación más reciente
                de los convocados.

        Returns:
            El `ActaCompromiso` persistido con sus participantes.

        Raises:
            ValidationError: Si no hay nadie elegible o el plazo no es válido.
        """
        from apps.afectaciones.models import Afectacion
        from apps.auditoria.models import Alerta
        from apps.personal.models import ActaCompromiso, ActaCompromisoParticipante

        dias = int(plazo_dias or PersonalService.PLAZO_REGULARIZACION_DIAS)
        if dias < 1 or dias > 365:
            raise ValidationError("El plazo de compromiso debe estar entre 1 y 365 días.")

        ahora = timezone.now()

        # Effective ids to call: if none given, everyone with something pending.
        if personal_ids:
            candidatos = list(
                Personal.objects.filter(pk__in=personal_ids).select_related("grado", "categoria")
            )
            faltantes = set(personal_ids) - {p.id for p in candidatos}
            if faltantes:
                raise ValidationError(
                    f"No existe personal con id={sorted(faltantes)[0]}."
                )
        else:
            candidatos = list(
                ActaCompromisoService._elegibles().select_related("grado", "categoria")
            )

        if not candidatos:
            raise ValidationError(
                "No hay efectivos con novedades o devoluciones pendientes para "
                "convocar a un acta de compromiso."
            )

        # ── Snapshot de lo que debe cada uno ──
        afectaciones = (
            Afectacion.objects.filter(
                personal__in=[p.id for p in candidatos],
                estado=Afectacion.EstadoAfectacion.ACTIVA,
            )
            .select_related("equipamiento", "equipamiento__tipo")
            .order_by("personal_id", "fecha_afectacion")
        )
        por_persona: dict[int, list] = {p.id: [] for p in candidatos}
        for af in afectaciones:
            por_persona[af.personal_id].append(af)

        # Faltantes detectados al internar: también son "lo que debe" y van al
        # acta con su propio detalle (tipo, descripción y cantidad).
        from apps.operaciones.services import NovedadInternamientoService

        faltantes_por_persona = NovedadInternamientoService.pendientes_por_personal(
            [p.id for p in candidatos]
        )

        # Alertas de devolución vencida: confirman el carácter "pendiente".
        vencidas_ids = set(
            Alerta.objects.filter(
                personal__in=[p.id for p in candidatos],
                tipo=Alerta.TipoAlerta.AFECTACION_VENCIDA,
                resuelta=False,
            ).values_list("personal_id", flat=True)
        )

        # Encargado que constata la falta: si no viene indicado, se toma el de la
        # afectación más reciente entre los convocados (es quien registró el
        # equipo y, con él, el faltante).
        if encargado is None:
            encargado = (
                Afectacion.objects.filter(
                    personal__in=[p.id for p in candidatos],
                    estado=Afectacion.EstadoAfectacion.ACTIVA,
                    encargado__isnull=False,
                )
                .select_related("encargado", "encargado__grado")
                .order_by("-fecha_afectacion", "-id")
                .values_list("encargado", flat=True)
                .first()
            )
            if encargado is not None:
                encargado = Personal.objects.select_related("grado").get(pk=encargado)

        acta = ActaCompromiso.objects.create(
            codigo=ActaCompromisoService._siguiente_codigo(ahora),
            fecha_emision=ahora,
            plazo_dias=dias,
            # La fecha límite se cuenta en hora local del usuario: usar la fecha
            # UTC desplazaría el vencimiento un día en la noche (UTC ya es el
            # día siguiente en Lima y el acta quedaría con un plazo de más).
            fecha_limite=timezone.localtime(ahora).date() + timedelta(days=dias),
            lugar=lugar or "Lima",
            motivo=(motivo or "").strip(),
            generado_por=generado_por,
            encargado=encargado,
            encargado_texto=ActaCompromisoService._texto_encargado(encargado),
        )

        creados = 0
        for persona in candidatos:
            suyas = por_persona.get(persona.id, [])
            sus_faltantes = faltantes_por_persona.get(persona.id, [])
            if not persona.tiene_novedad_pendiente and not suyas and not sus_faltantes:
                continue

            equipos = [
                ActaCompromisoService._snapshot_equipo(af, ahora)
                for af in suyas
            ]
            dias_max = max((e["dias_pendientes"] for e in equipos), default=0)

            # El motivo del acta concatena el texto libre de las afectaciones y
            # los faltantes estructurados del internamiento, para que el
            # documento muestre todo lo que debe, sin omitir ninguno.
            observacion = " | ".join(
                p for p in (
                    ActaCompromisoService._observacion_de(suyas),
                    *(
                        NovedadInternamientoService._texto_faltante(n)
                        for n in sus_faltantes
                    ),
                )
                if p
            )
            tiene_novedad = bool(persona.tiene_novedad_pendiente or observacion)

            ActaCompromisoParticipante.objects.create(
                acta=acta,
                personal=persona,
                grado=persona.grado.nombre if persona.grado else "",
                cip=persona.cip,
                dni=persona.dni or "",
                nombres=persona.nombres,
                apellidos=persona.apellidos,
                tiene_novedad=tiene_novedad,
                motivo_novedad=observacion,
                equipos=equipos,
                dias_pendientes_max=dias_max,
            )
            creados += 1

        if not creados:
            raise ValidationError(
                "Ningún efectivo seleccionado tiene novedades o equipos pendientes."
            )

        return acta

    @staticmethod
    def _elegibles():
        """QuerySet de los efectivos que deben firmar: con novedad o devolución vencida."""
        from apps.auditoria.models import Alerta

        return Personal.objects.filter(
            Q(tiene_novedad_pendiente=True)
            | Q(
                alertas__tipo=Alerta.TipoAlerta.AFECTACION_VENCIDA,
                alertas__resuelta=False,
            )
        ).distinct()

    @staticmethod
    def _snapshot_equipo(afectacion, ahora) -> dict:
        """Congela en un dict la información de un equipo pendiente de devolución."""
        equip = afectacion.equipamiento
        dias = max((ahora - afectacion.fecha_afectacion).days, 0)
        return {
            "afectacion_id": afectacion.id,
            "tipo": equip.tipo.nombre if equip.tipo else "",
            "marca": getattr(equip, "marca", "") or "",
            "modelo": equip.modelo or "",
            "numero_serie": equip.numero_serie or "",
            "cantidad": afectacion.cantidad,
            "fecha_afectacion": afectacion.fecha_afectacion.strftime("%Y-%m-%d"),
            "dias_pendientes": dias,
        }

    @staticmethod
    def _observacion_de(afectaciones: list) -> str:
        """Devuelve la observación de faltante más reciente, sin duplicados."""
        vistas: list[str] = []
        for af in sorted(afectaciones, key=lambda a: a.fecha_afectacion, reverse=True):
            texto = (af.observaciones or "").strip()
            if texto and texto not in vistas:
                vistas.append(texto)
        return vistas[0] if vistas else ""

    @staticmethod
    def _texto_encargado(encargado: Personal | None) -> str:
        """
        Línea de identificación del encargado tal como se imprime en el acta,
        congelada al emitir para que el documento no cambie después.
        """
        if encargado is None:
            return ""
        grado = (
            f"{encargado.grado.nombre} PNP"
            if getattr(encargado, "grado", None)
            else "PNP"
        )
        return f"{grado} {encargado.apellidos}, {encargado.nombres} – CIP {encargado.cip}"

    @staticmethod
    def listar_encargados() -> list[dict]:
        """
        Encargados disponibles para_constatar.

        Son los efectivos que ya han entregado equipamiento (registrados como
        `Afectacion.encargado`): data real del sistema, sin listas fijas en el
        código.
        """
        from apps.afectaciones.models import Afectacion

        ids = (
            Afectacion.objects.filter(encargado__isnull=False)
            .values_list("encargado_id", flat=True)
            .distinct()
        )
        return [
            {
                "id": p.id,
                "cip": p.cip,
                "nombres": p.nombres,
                "apellidos": p.apellidos,
                "grado": p.grado.nombre if p.grado else "",
                "texto": ActaCompromisoService._texto_encargado(p),
            }
            for p in Personal.objects.filter(pk__in=list(ids))
            .select_related("grado")
            .order_by("apellidos", "nombres")
        ]

    @staticmethod
    def _siguiente_codigo(fecha_emision) -> str:
        """Correlativo anual del acta: ACTA-<año>-<consecutivo>."""
        from apps.personal.models import ActaCompromiso

        prefijo = f"ACTA-{timezone.localtime(fecha_emision).year}-"
        ultimo = (
            ActaCompromiso.objects.filter(codigo__startswith=prefijo)
            .order_by("-codigo")
            .values_list("codigo", flat=True)
            .first()
        )
        consecutivo = 1
        if ultimo:
            try:
                consecutivo = int(ultimo.rsplit("-", 1)[1]) + 1
            except (IndexError, ValueError):
                consecutivo = 1
        return f"{prefijo}{consecutivo:04d}"

    # ── Consulta ────────────────────────────────────────────────────
    @staticmethod
    def listar(limit: int = 100) -> list["ActaCompromiso"]:
        from apps.personal.models import ActaCompromiso

        return list(
            ActaCompromiso.objects.select_related("generado_por", "encargado", "encargado__grado")
            .prefetch_related("participantes")
            .all()[:limit]
        )

    @staticmethod
    def obtener(acta_id: int) -> "ActaCompromiso":
        from apps.personal.models import ActaCompromiso

        try:
            return (
                ActaCompromiso.objects.select_related(
                    "generado_por", "encargado", "encargado__grado"
                )
                .prefetch_related("participantes__personal")
                .get(pk=acta_id)
            )
        except ActaCompromiso.DoesNotExist as exc:
            raise ValidationError(f"No existe acta de compromiso con id={acta_id}.") from exc

    @staticmethod
    def elegibles_para_convocar() -> list[dict]:
        """
        Lista de los efectivos que deben firmar, para que la pantalla muestre
        la lista antes de generar el acta.
        """
        from apps.afectaciones.models import Afectacion
        from apps.auditoria.models import Alerta

        ahora = timezone.now()
        vencida_ids = set(
            Alerta.objects.filter(
                tipo=Alerta.TipoAlerta.AFECTACION_VENCIDA, resuelta=False
            ).values_list("personal_id", flat=True)
        )

        # Mismo criterio que la emisión: novedad abierta o devolución vencida.
        personas = (
            ActaCompromisoService._elegibles()
            .select_related("grado")
            .distinct()
        )

        resultado: list[dict] = []
        for persona in personas:
            afectaciones = list(
                Afectacion.objects.filter(
                    personal=persona, estado=Afectacion.EstadoAfectacion.ACTIVA
                ).select_related("equipamiento")
            )
            if not persona.tiene_novedad_pendiente and not afectaciones:
                continue
            observacion = ActaCompromisoService._observacion_de(afectaciones)
            dias_max = max(
                (max((ahora - a.fecha_afectacion).days, 0) for a in afectaciones),
                default=0,
            )
            resultado.append(
                {
                    "personal_id": persona.id,
                    "cip": persona.cip,
                    "nombres": persona.nombres,
                    "apellidos": persona.apellidos,
                    "grado": persona.grado.nombre if persona.grado else "",
                    "tiene_novedad": bool(persona.tiene_novedad_pendiente or observacion),
                    "observacion": observacion,
                    "equipos_pendientes": len(afectaciones),
                    "dias_pendientes_max": dias_max,
                    "devolucion_vencida": persona.id in vencida_ids,
                }
            )

        # Primero lo más atrasado, luego lo que tiene novedad.
        resultado.sort(
            key=lambda e: (not e["tiene_novedad"], -e["dias_pendientes_max"], e["apellidos"])
        )
        return resultado

    # ── Firma ───────────────────────────────────────────────────────
    @staticmethod
    @transaction.atomic
    def registrar_firma(
        acta_id: int, personal_id: int, firmado_por: Personal | None = None,
        observacion: str = "",
    ) -> "ActaCompromiso":
        """
        Registra la firma de un participante. Si firman todos, el acta se
        cierra automáticamente.

        Raises:
            ValidationError: Si el acta no existe, el efectivo no participa,
                o la firma ya estaba registrada.
        """
        from apps.personal.models import ActaCompromisoParticipante

        acta = ActaCompromisoService.obtener(acta_id)
        try:
            participante = acta.participantes.select_related("personal").get(personal_id=personal_id)
        except ActaCompromisoParticipante.DoesNotExist as exc:
            raise ValidationError(
                f"El efectivo con id={personal_id} no participa en el acta {acta.codigo}."
            ) from exc

        if participante.firmado:
            raise ValidationError(
                f"La firma de {participante.cip} ya estaba registrada el "
                f"{participante.firmado_en:%Y-%m-%d %H:%M}."
            )

        ahora = timezone.now()
        participante.firmado = True
        participante.firmado_en = ahora
        participante.firmado_por = firmado_por
        participante.observacion_firma = (observacion or "").strip()[:255]
        participante.save(
            update_fields=["firmado", "firmado_en", "firmado_por", "observacion_firma"]
        )

        # Cierra el acta cuando ya no queda nadie por firmar.
        pendientes = acta.participantes.filter(firmado=False).count()
        if pendientes == 0:
            acta.estado = acta.Estado.CERRADA
            acta.fecha_cierre = ahora
            acta.save(update_fields=["estado", "fecha_cierre"])

        return acta

    # ── Serialización para la API ───────────────────────────────────
    @staticmethod
    def serializar(acta) -> dict:
        """Convierte el acta (con participantes) al formato que consume el front."""
        participantes = list(acta.participantes.all())
        firmados = [p for p in participantes if p.firmado]
        return {
            "id": acta.id,
            "codigo": acta.codigo,
            "fecha_emision": acta.fecha_emision,
            "plazo_dias": acta.plazo_dias,
            "fecha_limite": acta.fecha_limite,
            "lugar": acta.lugar,
            "motivo": acta.motivo,
            "estado": acta.estado,
            "estado_label": acta.get_estado_display(),
            "generado_por": (
                {
                    "id": acta.generado_por.id,
                    "cip": acta.generado_por.cip,
                    "nombres": acta.generado_por.nombres,
                    "apellidos": acta.generado_por.apellidos,
                }
                if acta.generado_por
                else None
            ),
            "encargado": (
                {
                    "id": acta.encargado.id,
                    "cip": acta.encargado.cip,
                    "nombres": acta.encargado.nombres,
                    "apellidos": acta.encargado.apellidos,
                    "grado": acta.encargado.grado.nombre if acta.encargado.grado else "",
                }
                if acta.encargado
                else None
            ),
            "encargado_texto": acta.encargado_texto,
            "total_participantes": len(participantes),
            "total_firmados": len(firmados),
            "pendientes_de_firma": len(participantes) - len(firmados),
            "todos_firmaron": bool(participantes) and len(firmados) == len(participantes),
            "participantes": [
                {
                    "personal_id": p.personal_id,
                    "cip": p.cip,
                    "dni": p.dni,
                    "nombres": p.nombres,
                    "apellidos": p.apellidos,
                    "grado": p.grado,
                    "tiene_novedad": p.tiene_novedad,
                    "motivo_novedad": p.motivo_novedad,
                    "equipos": p.equipos,
                    "dias_pendientes_max": p.dias_pendientes_max,
                    "firmado": p.firmado,
                    "firmado_en": p.firmado_en,
                    "observacion_firma": p.observacion_firma,
                }
                for p in participantes
            ],
        }


@dataclass(frozen=True)
class RetiroPersonalItemDTO:
    """Estructura de entrada para un efectivo incluido en una baja de personal."""

    personal_id: int
    observacion: str = ""


@dataclass(frozen=True)
class RetiroPersonalDTO:
    """Estructura de datos de entrada para una baja de personal."""

    motivo_tipo: str
    documento_tipo: str
    documento_numero: str
    documento_fecha: date
    motivo: str
    unidad_destino: str = ""
    documento_referencia: str = ""
    observaciones: str = ""
    registrado_por_id: int | None = None
    items: tuple[RetiroPersonalItemDTO, ...] = ()


class RetiroPersonalService:
    """Servicio encargado de las bajas de personal (retiro del sistema)."""

    @staticmethod
    @transaction.atomic
    def registrar(data: RetiroPersonalDTO) -> RetiroPersonal:
        """
        Registra una baja de personal.

        Reglas de negocio:
        - Debe incluir al menos un efectivo, sin duplicados.
        - El efectivo debe existir y no estar ya en estado RETIRADO.
        - No puede retirarse un efectivo con afectaciones activas (equipos en
          custodia): primero deben devolverse al almacén.
        - No puede retirarse un efectivo con equipo en servicio sin retorno.
        - El motivo y el número de documento son obligatorios.

        El efectivo NO se elimina físicamente: pasa a estado RETIRADO para
        conservar la trazabilidad de sus afectaciones, servicios y actas.
        """
        if not data.items:
            raise ValidationError("Debe incluir al menos un efectivo a dar de baja.")

        ids = [it.personal_id for it in data.items]
        if len(ids) != len(set(ids)):
            raise ValidationError("Un efectivo no puede incluirse dos veces en la misma baja.")

        if not data.motivo.strip():
            raise ValidationError("El motivo de la baja es obligatorio.")
        if not data.documento_numero.strip():
            raise ValidationError("El número del documento es obligatorio.")
        if not data.documento_fecha:
            raise ValidationError("La fecha del documento es obligatoria.")

        from apps.afectaciones.models import Afectacion
        from apps.operaciones.models import MovimientoEquipo

        personas = (
            Personal.objects.select_related("categoria", "grado")
            .filter(pk__in=ids)
        )
        por_id = {p.id: p for p in personas}
        faltantes = [pid for pid in ids if pid not in por_id]
        if faltantes:
            raise ValidationError(
                [f"No existe personal con id={pid}." for pid in faltantes]
            )

        bloqueos: list[str] = []
        for pid in ids:
            persona = por_id[pid]
            if persona.estado == Personal.EstadoOperativo.RETIRADO:
                bloqueos.append(
                    f"CIP {persona.cip} ({persona.apellidos}, {persona.nombres}) "
                    "ya se encuentra retirado del sistema."
                )
                continue
            if Afectacion.objects.filter(
                personal=persona, estado="ACTIVA"
            ).exists():
                bloqueos.append(
                    f"CIP {persona.cip} ({persona.apellidos}, {persona.nombres}) "
                    "tiene equipos afectados en custodia: deben devolverse antes "
                    "de la baja."
                )
                continue
            if MovimientoEquipo.objects.filter(
                personal=persona, estado_salida="EN_SERVICIO"
            ).exists():
                bloqueos.append(
                    f"CIP {persona.cip} ({persona.apellidos}, {persona.nombres}) "
                    "tiene equipo en servicio sin retorno: debe regularizarse antes "
                    "de la baja."
                )
                continue
        if bloqueos:
            raise ValidationError(bloqueos)

        registrado_por = None
        if data.registrado_por_id:
            registrado_por = Personal.objects.filter(pk=data.registrado_por_id).first()

        retiro = RetiroPersonal.objects.create(
            motivo_tipo=data.motivo_tipo,
            unidad_destino=data.unidad_destino.strip(),
            documento_tipo=data.documento_tipo,
            documento_numero=data.documento_numero.strip(),
            documento_fecha=data.documento_fecha,
            documento_referencia=data.documento_referencia.strip(),
            motivo=data.motivo.strip(),
            observaciones=data.observaciones.strip(),
            registrado_por=registrado_por,
        )

        por_observacion = {it.personal_id: (it.observacion or "").strip() for it in data.items}
        for pid in ids:
            persona = por_id[pid]
            afectaciones_previas = Afectacion.objects.filter(personal=persona).exists()
            novedad_previa = bool(persona.tiene_novedad_pendiente)
            RetiroPersonalItem.objects.create(
                retiro=retiro,
                personal=persona,
                cip=persona.cip,
                dni=persona.dni,
                nombres=persona.nombres,
                apellidos=persona.apellidos,
                grado=persona.grado.nombre if persona.grado else "",
                categoria=persona.categoria.nombre if persona.categoria else "",
                estado_anterior=persona.estado,
                estado_nuevo=Personal.EstadoOperativo.RETIRADO,
                tenia_afectaciones=afectaciones_previas,
                tenia_novedad=novedad_previa,
                observacion=por_observacion.get(pid, ""),
            )

        Personal.objects.filter(pk__in=ids).update(
            estado=Personal.EstadoOperativo.RETIRADO
        )

        return retiro

    @staticmethod
    def listar() -> list[RetiroPersonal]:
        return list(
            RetiroPersonal.objects.select_related("registrado_por")
            .prefetch_related("items")
            .order_by("-creado_en")
        )

    @staticmethod
    def obtener(retiro_id: int) -> RetiroPersonal:
        try:
            return RetiroPersonal.objects.select_related("registrado_por").prefetch_related("items").get(pk=retiro_id)
        except RetiroPersonal.DoesNotExist as exc:
            raise ValidationError(f"No existe la baja de personal con id={retiro_id}.") from exc
