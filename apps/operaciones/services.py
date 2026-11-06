"""
Capa de servicios del módulo OPERACIONES (SIGARM).

Contiene la lógica de negocio para:
- Apertura y cierre de Servicios Diarios con sus Movimientos de Equipo.
- Planificación, inicio y finalización de Comisiones.
- Internamiento y reingreso de equipamiento.
- Registro de alertas y eventos de seguridad ante no-retornos/extraviados.

Reutiliza los servicios existentes de `alertas` y `auditoria` para
mantener una única fuente de creación de Alertas y EventoSeguridad.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.afectaciones.models import Afectacion
from apps.alertas.services import AlertaService
from apps.armamento.models import Equipamiento
from apps.auditoria.models import EventoSeguridad
from apps.auditoria.services import EventoSeguridadService
from apps.operaciones.models import (
    ComisionServicio,
    InternamientoEquipo,
    MovimientoEquipo,
    NovedadInternamiento,
    ServicioDiario,
)
from apps.personal.models import Personal

# Cantidad máxima de unidades por tipo de equipamiento y por personal.
# Se normaliza el nombre del tipo (mayúsculas, sin acentos ni espacios).
MAX_POR_TIPO: dict[str, int] = {
    "PLACA_BALISTICA": 2,
}

ESTADOS_RETORNO_NO_OK: tuple[str, ...] = (
    MovimientoEquipo.EstadoSalida.NO_RETORNO,
    MovimientoEquipo.EstadoSalida.EXTRAVIADO,
)


# ======================================================================
# DTOs de entrada
# ======================================================================
@dataclass(frozen=True)
class MovimientoInputDTO:
    """Un movimiento (equipo + portador) dentro de un servicio o comisión."""

    personal_id: int
    equipamiento_id: int
    afectacion_id: int | None = None
    origen: str = MovimientoEquipo.Origen.AFECTADO
    motivo_excepcion: str = ""
    hora_salida: str | None = None
    hora_retorno_prevista: str | None = None
    cantidad: int = 1


@dataclass(frozen=True)
class AbrirServicioDTO:
    """Datos de entrada para abrir un servicio diario."""

    fecha: str | None = None
    grupo: str = "ALFA"
    turno: str = ServicioDiario.Turno.DIA
    tipo_servicio_id: int | None = None
    abierto_por_id: int | None = None
    autorizado_por_id: int | None = None
    observaciones: str = ""
    movimientos: tuple[MovimientoInputDTO, ...] = ()


@dataclass(frozen=True)
class RetornoEquipoDTO:
    """Resultado de retorno de un único movimiento."""

    estado: str
    estado_bien: str | None = None
    obs: str = ""
    hora_retorno_real: str | None = None


@dataclass(frozen=True)
class NovedadInternamientoDTO:
    """Un faltante detectado al internar un equipo."""

    tipo: str
    descripcion: str
    cantidad: int = 1
    observaciones: str = ""


@dataclass(frozen=True)
class InternamientoDTO:
    """Datos de entrada para internar un equipo."""

    equipamiento_id: int
    tipo: str
    origen_internamiento: str
    motivo: str
    responsable_id: int
    fecha_ingreso: str | None = None
    fecha_egreso_prevista: str | None = None
    documento_sustento: object | None = None
    servicio_diario_id: int | None = None
    comision_id: int | None = None
    # Faltantes detectados en la revisión del equipo al internarlo. Si viene
    # alguno, se atribuye al efectivo que lo tenía y arranca su plazo de
    # regularización.
    novedades: tuple[NovedadInternamientoDTO, ...] = ()


# ======================================================================
# Utilidades
# ======================================================================
def _normalizar_tipo(nombre: str) -> str:
    """'Placa Balística' -> 'PLACA_BALISTICA'."""
    nombre = unicodedata.normalize("NFKD", nombre or "")
    nombre = "".join(c for c in nombre if not unicodedata.combining(c))
    return nombre.upper().replace(" ", "_")


def _obtener_personal(personal_id: int) -> Personal:
    try:
        return Personal.objects.get(pk=personal_id)
    except Personal.DoesNotExist as exc:
        raise ValidationError(f"No existe personal con id={personal_id}.") from exc


def _obtener_equipamiento(equipamiento_id: int) -> Equipamiento:
    try:
        return Equipamiento.objects.get(pk=equipamiento_id)
    except Equipamiento.DoesNotExist as exc:
        raise ValidationError(
            f"No existe equipamiento con id={equipamiento_id}."
        ) from exc


def _registrar_alerta_y_evento(mov: MovimientoEquipo) -> None:
    """Crea Alerta + EventoSeguridad ante NO_RETORNO / EXTRAVIADO."""
    descripcion = (
        f"El equipo {mov.equipamiento} en estado '{mov.get_estado_salida_display()}' "
        f"no fue devuelto. Portador: {mov.personal}."
    )
    AlertaService.crear_alerta_si_no_existe(
        tipo="NO_RETORNO",
        nivel="CRITICA",
        mensaje=descripcion,
        equipamiento=mov.equipamiento,
        personal=mov.personal,
    )
    EventoSeguridadService.registrar_evento(
        tipo=EventoSeguridad.TipoEvento.EQUIPAMIENTO_EXTRAVIADO,
        severidad=EventoSeguridad.Severidad.ALTA,
        descripcion=descripcion,
        personal=mov.personal,
    )


def _aplicar_retorno(mov: MovimientoEquipo, dato: RetornoEquipoDTO, usuario: Personal) -> None:
    """Aplica el estado de retorno a un movimiento y dispara alertas."""
    mov.estado_salida = dato.estado
    mov.estado_bien = dato.estado_bien
    mov.observaciones_retorno = dato.obs
    mov.hora_retorno_real = dato.hora_retorno_real or timezone.now()
    mov.verificado_por = usuario
    mov.save(
        update_fields=[
            "estado_salida", "estado_bien", "observaciones_retorno",
            "hora_retorno_real", "verificado_por", "fecha_modificacion",
        ]
    )
    if dato.estado in ESTADOS_RETORNO_NO_OK:
        _registrar_alerta_y_evento(mov)


# ======================================================================
# Movimientos (validación compartida)
# ======================================================================
def _validar_y_crear_movimientos(
    contexto: ServicioDiario | ComisionServicio,
    movimientos_data: list[MovimientoInputDTO],
    autorizado_por: Personal,
) -> list[MovimientoEquipo]:
    """Crea los MovimientoEquipo de un servicio o comisión aplicando reglas.

    Reglas:
    1. Un N° de serie no puede repetirse en la misma carga.
    2. Un personal no puede estar EN_SERVICIO en otro servicio/comisión
       distinto (sí puede llevar varios equipos en la misma carga).
    3. Límite de unidades por tipo y por personal (`MAX_POR_TIPO`).
    4. Un equipo no puede estar ya EN_SERVICIO en otro movimiento.
    5. Un equipo internado no puede salir.
    6. Si ORIGEN != AFECTADO se exige motivo de excepción.
    """
    creados: list[MovimientoEquipo] = []
    series_vistas: set[str] = set()
    equipos_por_persona: dict[int, dict[str, int]] = {}

    es_servicio = isinstance(contexto, ServicioDiario)

    for data in movimientos_data:
        personal = _obtener_personal(data.personal_id)
        equipamiento = _obtener_equipamiento(data.equipamiento_id)

        # 1. Serie duplicada en la misma carga
        clave_serie = equipamiento.numero_serie or equipamiento.lote_codigo or str(equipamiento.id)
        if clave_serie in series_vistas:
            raise ValidationError(f"N° de serie/lote duplicado en la carga: {clave_serie}.")
        series_vistas.add(clave_serie)

        # 2. Personal ya EN_SERVICIO en otro servicio/comisión
        personal_en_otro = MovimientoEquipo.objects.filter(
            personal=personal,
            estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO,
        ).exclude(
            servicio_diario=contexto if es_servicio else None,
            comision=contexto if not es_servicio else None,
        ).exists()
        if personal_en_otro:
            raise ValidationError(f"{personal} ya tiene un movimiento activo en otro servicio/comisión.")

        # 3. Límite por tipo y personal
        tipo_norm = _normalizar_tipo(equipamiento.tipo.nombre)
        maximo = MAX_POR_TIPO.get(tipo_norm, 1)
        conteo = equipos_por_persona.setdefault(personal.id, {})
        conteo[tipo_norm] = conteo.get(tipo_norm, 0) + 1
        if conteo[tipo_norm] > maximo:
            raise ValidationError(
                f"{personal} excede el máximo de {maximo} unidades para {tipo_norm}."
            )

        # 4. Equipo ya EN_SERVICIO en otro movimiento activo
        if MovimientoEquipo.objects.filter(
            equipamiento=equipamiento,
            estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO,
        ).exclude(
            servicio_diario=contexto if es_servicio else None,
            comision=contexto if not es_servicio else None,
        ).exists():
            raise ValidationError(f"El equipo {equipamiento} ya está en servicio.")

        # 5. Equipo internado
        if InternamientoEquipo.objects.filter(
            equipamiento=equipamiento,
            estado=InternamientoEquipo.Estado.INTERNADO,
        ).exists():
            raise ValidationError(f"El equipo {equipamiento} está internado.")

        # 6. Motivo de excepción obligatorio
        if data.origen in ("NO_AFECTADO", "EXCEPCION") and not data.motivo_excepcion.strip():
            raise ValidationError(
                f"El equipo {equipamiento} requiere motivo de excepción."
            )

        afectacion = None
        if data.afectacion_id:
            try:
                afectacion = Afectacion.objects.get(pk=data.afectacion_id)
            except Afectacion.DoesNotExist as exc:
                raise ValidationError(
                    f"No existe afectación con id={data.afectacion_id}."
                ) from exc

        creados.append(
            MovimientoEquipo.objects.create(
                servicio_diario=contexto if es_servicio else None,
                comision=contexto if not es_servicio else None,
                personal=personal,
                equipamiento=equipamiento,
                afectacion=afectacion,
                origen=data.origen,
                motivo_excepcion=data.motivo_excepcion,
                autorizado_por=autorizado_por,
                hora_salida=data.hora_salida or timezone.now(),
                hora_retorno_prevista=(
                    data.hora_retorno_prevista
                    or (timezone.now() + timedelta(hours=8))
                ),
            )
        )

    return creados


def _precargar_afectaciones_activas_personal(personal_id: int) -> list[Afectacion]:
    """Afectaciones ACTIVAS de un efectivo, para precargarlas en el alta."""
    return list(
        Afectacion.objects.filter(
            personal_id=personal_id,
            estado=Afectacion.EstadoAfectacion.ACTIVA,
        ).select_related("equipamiento", "equipamiento__tipo")
    )


# ======================================================================
# Servicio Diario
# ======================================================================
class ServicioDiarioService:
    @staticmethod
    @transaction.atomic
    def abrir(data: AbrirServicioDTO) -> ServicioDiario:
        if data.fecha is None:
            fecha = timezone.localdate()
        elif isinstance(data.fecha, str):
            from django.utils.dateparse import parse_date

            fecha = parse_date(data.fecha)
            if fecha is None:
                raise ValidationError(f"Fecha inválida: {data.fecha}")
        else:
            fecha = data.fecha

        if ServicioDiario.objects.select_for_update().filter(
            fecha=fecha,
            grupo__nombre=data.grupo,
            turno=data.turno,
        ).exists():
            raise ValidationError(
                f"Ya existe un servicio para {fecha}, grupo {data.grupo} "
                f"en turno {data.turno}."
            )

        abierto_por = _obtener_personal(data.abierto_por_id)
        autorizado_por = _obtener_personal(data.autorizado_por_id)
        tipo_servicio = data.tipo_servicio_id

        from apps.operaciones.models import GrupoOperativo, TipoServicio

        try:
            grupo = GrupoOperativo.objects.get(nombre=data.grupo.upper())
        except GrupoOperativo.DoesNotExist as exc:
            raise ValidationError(f"Grupo operativo inválido: {data.grupo}") from exc

        if tipo_servicio is None:
            tipo_servicio = TipoServicio.objects.first()
        elif not isinstance(tipo_servicio, TipoServicio):
            try:
                tipo_servicio = TipoServicio.objects.get(pk=tipo_servicio)
            except TipoServicio.DoesNotExist as exc:
                raise ValidationError(
                    f"No existe tipo de servicio con id={tipo_servicio}."
                ) from exc

        servicio = ServicioDiario.objects.create(
            fecha=fecha,
            grupo=grupo,
            turno=data.turno,
            tipo_servicio=tipo_servicio,
            estado=ServicioDiario.Estado.EN_CURSO,
            abierto_por=abierto_por,
            autorizado_por=autorizado_por,
            observaciones=data.observaciones,
        )

        if data.movimientos:
            _validar_y_crear_movimientos(servicio, list(data.movimientos), autorizado_por)

        return servicio

    @staticmethod
    @transaction.atomic
    def cerrar(
        servicio_id: int,
        cerrado_por_id: int,
        estados_retorno: dict[int, RetornoEquipoDTO],
    ) -> ServicioDiario:
        servicio = ServicioDiario.objects.select_for_update().get(pk=servicio_id)
        cerrado_por = _obtener_personal(cerrado_por_id)

        for mov_id, dato in estados_retorno.items():
            mov = servicio.movimientos.select_for_update().get(pk=mov_id)
            _aplicar_retorno(mov, dato, cerrado_por)

        tiene_observado = servicio.movimientos.filter(
            estado_salida__in=ESTADOS_RETORNO_NO_OK
        ).exists()
        servicio.estado = (
            ServicioDiario.Estado.CERRADO_OBSERVADO
            if tiene_observado
            else ServicioDiario.Estado.CERRADO
        )
        servicio.cerrado_por = cerrado_por
        servicio.fecha_cierre = timezone.now()
        servicio.save(
            update_fields=["estado", "cerrado_por", "fecha_cierre"]
        )
        return servicio

    @staticmethod
    def precargar_afectaciones(grupo: str = "ALFA", turno: str = "DIA") -> list[dict]:
        """Precarga sugerida: afectaciones activas del personal del grupo.

        Solo considera efectivos y equipos sin un movimiento EN_SERVICIO activo,
        para que las sugerencias no sean rechazadas por la validación de alta.
        """
        personal_en_servicio = set(
            MovimientoEquipo.objects.filter(
                estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO
            ).values_list("personal_id", flat=True)
        )
        equipo_en_servicio = set(
            MovimientoEquipo.objects.filter(
                estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO
            ).values_list("equipamiento_id", flat=True)
        )
        resultado: list[dict] = []
        for p in Personal.objects.filter(grupo_servicio=grupo.upper(), estado="ACTIVO"):
            if p.pk in personal_en_servicio:
                continue
            for af in _precargar_afectaciones_activas_personal(p.pk):
                if af.equipamiento_id in equipo_en_servicio:
                    continue
                resultado.append(
                    {
                        "personal_id": p.pk,
                        "personal_label": f"{p.cip} - {p.apellidos}, {p.nombres}",
                        "equipamiento_id": af.equipamiento.pk,
                        "equipamiento_label": str(af.equipamiento),
                        "afectacion_id": af.pk,
                        "origen": "AFECTADO",
                    }
                )
        return resultado

    @staticmethod
    def agregar_equipo(
        servicio_id: int,
        movimientos_data: list[MovimientoInputDTO],
        autorizado_por_id: int,
    ) -> list[MovimientoEquipo]:
        servicio = ServicioDiario.objects.get(pk=servicio_id)
        if servicio.estado in (ServicioDiario.Estado.CERRADO, ServicioDiario.Estado.CERRADO_OBSERVADO):
            raise ValidationError("El servicio ya está cerrado; no se puede agregar equipo.")
        autorizado_por = _obtener_personal(autorizado_por_id)
        return _validar_y_crear_movimientos(servicio, movimientos_data, autorizado_por)


# ======================================================================
# Comisión
# ======================================================================
class ComisionService:
    @staticmethod
    @transaction.atomic
    def iniciar(
        comision_id: int,
        movimientos_data: list[MovimientoInputDTO],
        autorizado_por_id: int,
    ) -> ComisionServicio:
        comision = ComisionServicio.objects.select_for_update().get(pk=comision_id)
        if comision.estado != ComisionServicio.Estado.PLANIFICADA:
            raise ValidationError("La comisión no está en estado PLANIFICADA.")

        autorizado_por = _obtener_personal(autorizado_por_id)
        if movimientos_data:
            _validar_y_crear_movimientos(comision, movimientos_data, autorizado_por)
        elif not comision.movimientos.exists():
            raise ValidationError("La comisión no tiene movimientos que iniciar.")

        comision.estado = ComisionServicio.Estado.EN_CURSO
        comision.fecha_inicio_real = timezone.now()
        comision.save(
            update_fields=["estado", "fecha_inicio_real"]
        )
        return comision

    @staticmethod
    @transaction.atomic
    def finalizar(
        comision_id: int,
        usuario_id: int,
        estados_retorno: dict[int, RetornoEquipoDTO],
    ) -> ComisionServicio:
        comision = ComisionServicio.objects.select_for_update().get(pk=comision_id)
        usuario = _obtener_personal(usuario_id)

        for mov_id, dato in estados_retorno.items():
            mov = comision.movimientos.select_for_update().get(pk=mov_id)
            _aplicar_retorno(mov, dato, usuario)

            # Interviene la salida automática de comisión en el club
            if dato.estado_bien in (
                MovimientoEquipo.EstadoBien.DANADO,
                MovimientoEquipo.EstadoBien.INCOMPLETO,
            ):
                InternamientoEquipo.objects.create(
                    equipamiento=mov.equipamiento,
                    tipo=InternamientoEquipo.Tipo.MANTENIMIENTO,
                    origen_internamiento=InternamientoEquipo.Origen.COMISION,
                    comision_ref=comision,
                    motivo=f"Retorno de comisión con estado {dato.estado_bien}",
                    fecha_ingreso=timezone.localdate(),
                    responsable_recepcion=usuario,
                )

        comision.estado = ComisionServicio.Estado.FINALIZADA
        comision.fecha_fin_real = timezone.localdate()
        comision.fecha_cierre = timezone.now()
        comision.save(
            update_fields=["estado", "fecha_fin_real", "fecha_cierre"]
        )
        return comision

    @staticmethod
    @transaction.atomic
    def cancelar(comision_id: int, usuario_id: int, motivo: str = "") -> ComisionServicio:
        comision = ComisionServicio.objects.select_for_update().get(pk=comision_id)
        if comision.estado == ComisionServicio.Estado.FINALIZADA:
            raise ValidationError("La comisión ya fue finalizada.")

        comision.estado = ComisionServicio.Estado.CANCELADA
        comision.fecha_cierre = timezone.now()
        if motivo:
            comision.observaciones = (
                comision.observaciones + f"\n[{timezone.now()}] Cancelada por "
                f"{_obtener_personal(usuario_id)}: {motivo}"
            )
        comision.save(
            update_fields=["estado", "fecha_cierre", "observaciones"]
        )
        return comision

    @staticmethod
    def agregar_equipo(
        comision_id: int,
        movimientos_data: list[MovimientoInputDTO],
        autorizado_por_id: int,
    ) -> list[MovimientoEquipo]:
        comision = ComisionServicio.objects.get(pk=comision_id)
        if comision.estado not in (
            ComisionServicio.Estado.PLANIFICADA,
            ComisionServicio.Estado.EN_CURSO,
        ):
            raise ValidationError("La comisión no admite agregar equipos en este estado.")
        autorizado_por = _obtener_personal(autorizado_por_id)
        return _validar_y_crear_movimientos(comision, movimientos_data, autorizado_por)

    @staticmethod
    @transaction.atomic
    def relevar_personal(
        comision_id: int,
        movimiento_id: int,
        nuevo_personal_id: int,
        usuario_id: int,
    ) -> MovimientoEquipo:
        mov = MovimientoEquipo.objects.select_for_update().get(pk=movimiento_id)
        if mov.comision_id != comision_id:
            raise ValidationError("El movimiento no pertenece a esta comisión.")
        if mov.estado_salida != MovimientoEquipo.EstadoSalida.EN_SERVICIO:
            raise ValidationError("Solo se puede relevar un movimiento en servicio.")

        usr = _obtener_personal(usuario_id)
        nuevo = _obtener_personal(nuevo_personal_id)

        # El relevo cierra el movimiento del portador saliente y abre uno nuevo.
        mov.estado_salida = MovimientoEquipo.EstadoSalida.RETORNADO_OK
        mov.estado_bien = MovimientoEquipo.EstadoBien.BUENO
        mov.hora_retorno_real = timezone.now()
        mov.verificado_por = usr
        mov.observaciones_retorno = (
            f"{mov.observaciones_retorno}\nRelevado por {nuevo.get_full_name()}"
        ).strip()
        mov.save()

        return MovimientoEquipo.objects.create(
            comision=mov.comision,
            personal=nuevo,
            equipamiento=mov.equipamiento,
            afectacion=mov.afectacion,
            origen=mov.origen,
            motivo_excepcion=mov.motivo_excepcion,
            autorizado_por=usr,
            hora_salida=timezone.now(),
            hora_retorno_prevista=mov.hora_retorno_prevista,
        )


# ======================================================================
# Internamiento
# ======================================================================
class InternamientoService:
    @staticmethod
    @transaction.atomic
    def internar(data: InternamientoDTO) -> InternamientoEquipo:
        eq = Equipamiento.objects.select_for_update().get(pk=data.equipamiento_id)

        if MovimientoEquipo.objects.filter(
            equipamiento=eq,
            estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO,
        ).exists():
            raise ValidationError("El equipo está actualmente en servicio.")

        eq.estado = Equipamiento.EstadoEquipamiento.INTERNADO
        eq.save(update_fields=["estado", "actualizado_en"])

        from django.utils.dateparse import parse_date

        fecha_ingreso = data.fecha_ingreso
        if isinstance(fecha_ingreso, str):
            fecha_ingreso = parse_date(fecha_ingreso)
        fecha_ingreso = fecha_ingreso or timezone.localdate()

        fecha_egreso = data.fecha_egreso_prevista
        if isinstance(fecha_egreso, str):
            fecha_egreso = parse_date(fecha_egreso)

        kwargs: dict = {}
        if fecha_egreso:
            kwargs["fecha_egreso_prevista"] = fecha_egreso
        if data.documento_sustento:
            kwargs["documento_sustento"] = data.documento_sustento
        if data.servicio_diario_id:
            kwargs["servicio_diario_ref_id"] = data.servicio_diario_id
        if data.comision_id:
            kwargs["comision_ref_id"] = data.comision_id

        intern = InternamientoEquipo.objects.create(
            equipamiento=eq,
            tipo=data.tipo,
            origen_internamiento=data.origen_internamiento,
            motivo=data.motivo,
            fecha_ingreso=fecha_ingreso,
            responsable_recepcion=_obtener_personal(data.responsable_id),
            **kwargs,
        )

        if data.novedades:
            NovedadInternamientoService.registrar_para_internamiento(
                internamiento=intern,
                novedades=list(data.novedades),
                detectado_por=intern.responsable_recepcion,
            )

        return intern

    @staticmethod
    @transaction.atomic
    def reingresar(
        internamiento_id: int,
        usuario_id: int,
        observaciones: str = "",
    ) -> InternamientoEquipo:
        intern = InternamientoEquipo.objects.select_for_update().get(
            pk=internamiento_id
        )
        usuario = _obtener_personal(usuario_id)

        intern.estado = InternamientoEquipo.Estado.REINGRESADO
        intern.fecha_egreso_real = timezone.localdate()
        intern.observaciones = (
            intern.observaciones
            + f"\n[{timezone.now()}] Reingresado por {usuario}: {observaciones}"
        ).strip()
        intern.save(
            update_fields=["estado", "fecha_egreso_real", "observaciones"]
        )

        eq = intern.equipamiento
        eq.estado = Equipamiento.EstadoEquipamiento.DISPONIBLE
        eq.save(update_fields=["estado", "actualizado_en"])
        return intern

    @staticmethod
    @transaction.atomic
    def baja_definitiva(internamiento_id: int, usuario_id: int, motivo: str) -> InternamientoEquipo:
        intern = InternamientoEquipo.objects.select_for_update().get(
            pk=internamiento_id
        )
        if intern.estado != InternamientoEquipo.Estado.INTERNADO:
            raise ValidationError("El internamiento no está vigente.")

        intern.estado = InternamientoEquipo.Estado.BAJA_DEFINITIVA
        intern.observaciones = (
            intern.observaciones + f"\n[{timezone.now()}] Baja definitiva: {motivo}"
        ).strip()
        intern.save(
            update_fields=["estado", "observaciones"]
        )

        eq = intern.equipamiento
        eq.estado = Equipamiento.EstadoEquipamiento.BAJA
        eq.save(update_fields=["estado", "actualizado_en"])
        return intern


class NovedadInternamientoService:
    """
    Registro de faltantes detectados al internar un equipo.

    El área técnica revisa el equipo al internarlo (munición, accesorios, estado).
    Lo que no corresponde queda registrado acá y se atribuye al efectivo que lo
    tenía, mediante la afectación activa del equipamiento.

    Cada faltante registrado marca al efectivo con novedad pendiente, lo que lo
    incorpora al flujo ya existente: pantalla de Novedades, acta de compromiso y
    control de 7 días. No se crea un circuito paralelo.
    """

    @staticmethod
    def _afectacion_vigente(equipamiento_id: int) -> Afectacion | None:
        """Afectación activa del equipo: de ahí sale a quién se le atribuye."""
        return (
            Afectacion.objects.filter(
                equipamiento_id=equipamiento_id,
                estado=Afectacion.EstadoAfectacion.ACTIVA,
            )
            .select_related("personal")
            .order_by("-fecha_afectacion", "-id")
            .first()
        )

    @staticmethod
    def _texto_faltante(novedad: NovedadInternamiento) -> str:
        """
        Línea legible del faltante, como aparece en la pantalla de Novedades y
        en el acta de compromiso. Incluye el equipo para que el pendiente sea
        accionable sin consultar otra pantalla.
        """
        partes = [novedad.descripcion.strip()]
        if novedad.cantidad > 1:
            partes.insert(0, f"{novedad.cantidad} UNIDADES")
        cuerpo = " ".join(p for p in partes if p)
        linea = f"Falta ({novedad.get_tipo_display().upper()}): {cuerpo}"

        equipo = novedad.equipamiento
        if equipo is not None:
            modelo = (equipo.modelo or "").strip()
            serie = (equipo.numero_serie or "").strip()
            if modelo or serie:
                detalle = modelo + (f" S/N {serie}" if serie else "")
                linea = f"{linea} [{detalle}]"
        return linea

    @staticmethod
    @transaction.atomic
    def registrar_para_internamiento(
        internamiento: InternamientoEquipo,
        novedades: list,
        detectado_por: Personal | None = None,
    ) -> list[NovedadInternamiento]:
        """
        Registra los faltantes detectados sobre un internamiento ya creado.

        La atribución es automática: se busca la afectación activa del
        equipamiento. Si el equipo no tiene ninguna afectación activa (p. ej.
        un equipo del almacén sin portador asignado), no hay a quién cargarle
        el faltante y se rechaza con un mensaje claro, porque un faltante sin
        responsable no puede generar un compromiso de regularización.

        Args:
            internamiento: Internamiento ya creado.
            novedades: Lista de `NovedadInternamientoDTO`.
            detectado_por: Oficial que constata. Por defecto, quien recibe.

        Returns:
            Las novedades creadas.

        Raises:
            ValidationError: Si se envían faltantes sin afectación activa, o
                si algún dto viene incompleto.
        """
        if not novedades:
            return []

        # Import local: `personal.services` ya usa operaciones, y el import de
        # nivel superior cerraría un ciclo.
        from apps.personal.services import PersonalService

        afectacion = NovedadInternamientoService._afectacion_vigente(
            internamiento.equipamiento_id
        )
        if afectacion is None:
            raise ValidationError(
                "No se puede registrar la novedad: el equipo no tiene una "
                "afectación activa y por tanto no hay un efectivo responsable "
                "del faltante."
            )

        personal = afectacion.personal
        oficial = detectado_por or internamiento.responsable_recepcion
        validos = NovedadInternamiento.TipoFaltante.values

        creadas: list[NovedadInternamiento] = []
        for dato in novedades:
            descripcion = (getattr(dato, "descripcion", "") or "").strip()
            tipo = getattr(dato, "tipo", "")
            if not descripcion:
                raise ValidationError("Cada novedad debe describir el faltante.")
            if tipo not in validos:
                raise ValidationError(
                    f"Tipo de novedad inválido: '{tipo}'. "
                    f"Valores permitidos: {', '.join(validos)}."
                )
            cantidad = getattr(dato, "cantidad", 1) or 1
            if cantidad < 1:
                raise ValidationError(
                    f"La cantidad del faltante '{descripcion}' debe ser al menos 1."
                )

            creadas.append(
                NovedadInternamiento.objects.create(
                    internamiento=internamiento,
                    equipamiento=internamiento.equipamiento,
                    personal=personal,
                    afectacion=afectacion,
                    tipo=tipo,
                    descripcion=descripcion,
                    cantidad=cantidad,
                    detectado_por=oficial,
                    observaciones=(getattr(dato, "observaciones", "") or "").strip(),
                )
            )

        # Un solo marcado por persona: el cronómetro de 7 días corre desde la
        # primera constancia de novedad, no se reinicia por cada faltante.
        PersonalService.registrar_novedad(personal)
        return creadas

    @staticmethod
    @transaction.atomic
    def registrar_manual(
        personal: Personal,
        tipo: str,
        descripcion: str,
        cantidad: int = 1,
        equipamiento_id: int | None = None,
        detectado_por: Personal | None = None,
        observaciones: str = "",
    ) -> list[NovedadInternamiento]:
        """
        Registra una novedad/faltante sin internamiento asociado.

        Pensado para el control diario: un caso aislado que no nace de la
        revisión de un arma internada pero que debe seguir el mismo circuito de
        regularización (pantalla de Novedades, acta de compromiso y plazo).

        El equipo es opcional. Si se indica, se enlaza su afectación activa
        (si la tiene) para dejar trazabilidad; si no, la novedad queda solo
        atribuida al efectivo.
        """
        from apps.personal.services import PersonalService

        descripcion = (descripcion or "").strip()
        if not descripcion:
            raise ValidationError("La descripción de la novedad es obligatoria.")

        validos = NovedadInternamiento.TipoFaltante.values
        if tipo not in validos:
            raise ValidationError(
                f"Tipo de novedad inválido: '{tipo}'. "
                f"Valores permitidos: {', '.join(validos)}."
            )

        cantidad = 1 if cantidad is None else int(cantidad)
        if cantidad < 1:
            raise ValidationError("La cantidad de la novedad debe ser al menos 1.")

        equipamiento = None
        afectacion = None
        if equipamiento_id:
            equipamiento = Equipamiento.objects.filter(pk=equipamiento_id).first()
            if equipamiento is None:
                raise ValidationError(
                    f"No existe equipamiento con id={equipamiento_id}."
                )
            afectacion = NovedadInternamientoService._afectacion_vigente(
                equipamiento.id
            )

        creada = NovedadInternamiento.objects.create(
            internamiento=None,
            equipamiento=equipamiento,
            personal=personal,
            afectacion=afectacion,
            tipo=tipo,
            descripcion=descripcion,
            cantidad=cantidad,
            detectado_por=detectado_por or personal,
            observaciones=(observaciones or "").strip(),
        )

        # Marca al efectivo con novedad pendiente: entra al mismo flujo de 7 días.
        PersonalService.registrar_novedad(personal)
        return [creada]

    @staticmethod
    @transaction.atomic
    def regularizar(novedad_id: int, regularizado_por: Personal) -> NovedadInternamiento:
        """Cierra un faltante como regularizado."""
        try:
            novedad = NovedadInternamiento.objects.select_for_update().get(pk=novedad_id)
        except NovedadInternamiento.DoesNotExist as exc:
            raise ValidationError(
                f"No existe novedad de internamiento con id={novedad_id}."
            ) from exc

        if novedad.estado != NovedadInternamiento.Estado.PENDIENTE:
            raise ValidationError(
                f"La novedad #{novedad_id} ya está en estado "
                f"{novedad.get_estado_display()}."
            )

        novedad.estado = NovedadInternamiento.Estado.REGULARIZADO
        novedad.fecha_regularizacion = timezone.now()
        novedad.save(update_fields=["estado", "fecha_regularizacion"])

        # Si era el último faltante pendiente del efectivo, su novedad queda
        # cerrada: no tiene sentido dejar el cronómetro corriendo.
        from apps.personal.services import PersonalService

        quedan = NovedadInternamiento.objects.filter(
            personal=novedad.personal,
            estado=NovedadInternamiento.Estado.PENDIENTE,
        ).exists()
        if not quedan:
            otras = Afectacion.objects.filter(
                personal=novedad.personal,
                estado=Afectacion.EstadoAfectacion.ACTIVA,
            ).exclude(observaciones="").exists()
            if not otras and novedad.personal.tiene_novedad_pendiente:
                try:
                    PersonalService.regularizar_novedad(novedad.personal_id)
                except ValidationError:
                    # Si ya estaba cerrada, no es un problema: la meta es que
                    # no quede una novedad colgada sin faltantes que la justifiquen.
                    pass

        return novedad

    @staticmethod
    def pendientes_por_personal(personal_ids: list[int]) -> dict[int, list[NovedadInternamiento]]:
        """Faltantes pendientes agrupados por efectivo, para las actas y reportes."""
        if not personal_ids:
            return {}
        qs = (
            NovedadInternamiento.objects.filter(
                personal_id__in=personal_ids,
                estado=NovedadInternamiento.Estado.PENDIENTE,
            )
            .select_related("equipamiento", "equipamiento__tipo", "internamiento")
            .order_by("-fecha_deteccion", "-id")
        )
        agrupado: dict[int, list[NovedadInternamiento]] = {}
        for novedad in qs:
            agrupado.setdefault(novedad.personal_id, []).append(novedad)
        return agrupado