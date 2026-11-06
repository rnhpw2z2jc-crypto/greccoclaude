# SIGARM — Upgrade completo: Movimiento Diario, Comisiones, Internamiento e Importación desde documentos

> **Documento maestro para implementación en OpenCode / Claude Code**
> Proyecto: `D:\Proyectos\GRECCOCLAUDE`
> Fecha: 18/09/2026
> Base: `PLAN_UPGRADE_SIGARM.md` + requerimientos operativos conversados

---

## ÍNDICE

1. [Contexto y alcance](#1-contexto-y-alcance)
2. [Decisiones cerradas](#2-decisiones-cerradas)
3. [Modelo de datos](#3-modelo-de-datos)
4. [Reglas de negocio](#4-reglas-de-negocio)
5. [API endpoints](#5-api-endpoints)
6. [Flujos operativos](#6-flujos-operativos)
7. [Plantillas Excel](#7-plantillas-excel)
8. [Parser de documentos](#8-parser-de-documentos)
9. [Reportería](#9-reportería)
10. [Celery y alertas](#10-celery-y-alertas)
11. [Frontend (Vue 3)](#11-frontend-vue-3)
12. [Plan de fases](#12-plan-de-fases)
13. [Estructura de archivos](#13-estructura-de-archivos)
14. [Scripts generadores](#14-scripts-generadores)
15. [Checklist de implementación](#15-checklist-de-implementación)

---

## 1. Contexto y alcance

### 1.1 Qué es SIGARM hoy

Sistema web de control de armamento y equipamiento táctico del Batallón GRECCO / SAM DIROPESP (PNP). Stack actual:

- **Frontend:** Vue 3 + Vite 6 + Pinia + vue-router + axios + Tailwind (dark táctico)
- **Backend:** Django 6.0.6 + DRF 3.17.1 + Celery + Redis (eager en dev) + reportlab + openpyxl
- **BD:** SQLite (dev) / PostgreSQL (prod)
- **Auth activa:** sesión Django del Admin reutilizada por la SPA

### 1.2 Qué agrega este upgrade

Tres módulos nuevos + un sistema de importación:

| Módulo | Propósito |
|---|---|
| **Servicio Diario** | Control de salida/retorno de equipos en servicios de 1 día (máx 1 noche) |
| **Comisión** | Control de equipos en comisiones de 1–2 meses o indefinidas |
| **Internamiento** | Registro de ingreso/egreso de equipos al almacén por novedades |
| **Importación** | Lectura de Excel/Word/PDF para prellenar formularios |

### 1.3 Principio rector

La `Afectacion` existente **no se modifica**. Se convierte en el "título" bajo el cual ocurren múltiples `MovimientoEquipo` (salidas/retornos diarios o de comisión). **Servicio Diario** y **Comisión** son **entidades separadas** con ciclos de vida distintos, pero comparten una misma tabla de movimientos.

---

## 2. Decisiones cerradas

### 2.1 Decisiones del usuario

| # | Pregunta | Decisión |
|---|---|---|
| 1 | Duración Servicio Diario | Máximo 1 día (día para el otro) |
| 2 | Duración Comisión | 1 mes, 2 meses o indefinida |
| 3 | ¿Personal duplicado en servicio y comisión? | **No.** Un policía solo puede estar en uno de los dos |
| 4 | ¿Equipo afectado puede ir a otro policía? | **No.** Cada uno lleva su equipo afectado; si no tiene, se agrega uno disponible |
| 5 | Límite de equipos por policía | 1 por tipo, **excepto Placa Balística = 2** |
| 6 | Tipos de servicio | PATRULLAJE, OPERATIVO, SEGURIDAD, OTROS |
| 7 | Turnos | DIA, NOCHE |
| 8 | Grupos | ALFA, BRAVO |
| 9 | Rol en comisión | OPERADOR |
| 10 | Departamentos | Todos del Perú |
| 11 | Tipos de equipamiento | Los 9 ya existentes en `TipoEquipamiento` |
| 12 | CIP autorizador | 31444673 (admin) |
| 13 | Placas balísticas | Cuentan como 2 registros |
| 14 | Aprobación de requerimientos | Admin del sistema |

### 2.2 Tipos de equipamiento (lista cerrada)

| Código | Nombre | Máx/policía |
|---|---|---|
| `PISTOLA` | Pistola | 1 |
| `FUSIL` | Fusil | 1 |
| `CARABINA` | Carabina | 1 |
| `GRILLETE` | Grillete | 1 |
| `MIRA` | Mira | 1 |
| `LINTERNA` | Linterna | 1 |
| `CASCO_BALISTICO` | Casco Balístico | 1 |
| `PLACA_BALISTICA` | Placa Balística | **2** |
| `ESCUDO_BALISTICO` | Escudo Balístico | 1 |

### 2.3 Departamentos del Perú

```
AMAZONAS, ÁNCASH, APURÍMAC, AREQUIPA, AYACUCHO, CAJAMARCA,
CALLAO, CUSCO, HUANCAVELICA, HUÁNUCO, ICA, JUNÍN, LA LIBERTAD,
LAMBAYEQUE, LIMA, LORETO, MADRE DE DIOS, MOQUEGUA, PASCO, PIURA,
PUNO, SAN MARTÍN, TACNA, TUMBES, UCAYALI
```

---

## 3. Modelo de datos

### 3.1 Nueva app: `apps/operaciones/`

```
apps/operaciones/
├── __init__.py
├── apps.py
├── models.py
├── services.py
├── serializers.py
├── views.py
├── urls.py
├── admin.py
├── reportes.py
├── tasks.py
├── parsers/
│   ├── __init__.py
│   ├── base.py
│   ├── excel_parser.py
│   ├── word_parser.py
│   └── pdf_parser.py
├── templates/
│   └── operaciones/
│       ├── servicio_diario_pdf.html
│       ├── comision_inicio_pdf.html
│       ├── comision_seguimiento_pdf.html
│       └── comision_cierre_pdf.html
└── migrations/
```

### 3.2 Modelos

```python
# apps/operaciones/models.py

from django.db import models
from django.core.validators import RegexValidator
from django.db.models import Q, F, CheckConstraint, UniqueConstraint


# ─────────────────────────────────────────────────────────────
# Catálogos
# ─────────────────────────────────────────────────────────────

class TipoServicio(models.Model):
    """PATRULLAJE, OPERATIVO, SEGURIDAD, OTROS"""
    nombre = models.CharField(max_length=50, unique=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Tipo de Servicio'
        verbose_name_plural = 'Tipos de Servicio'

    def __str__(self):
        return self.nombre


class GrupoOperativo(models.Model):
    """ALFA, BRAVO"""
    nombre = models.CharField(max_length=20, unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Grupo Operativo'
        verbose_name_plural = 'Grupos Operativos'

    def __str__(self):
        return self.nombre


# ─────────────────────────────────────────────────────────────
# Servicio Diario
# ─────────────────────────────────────────────────────────────

class ServicioDiario(models.Model):
    ESTADO_CHOICES = [
        ('ABIERTO', 'Abierto'),
        ('EN_CURSO', 'En curso'),
        ('CERRADO', 'Cerrado'),
        ('CERRADO_OBSERVADO', 'Cerrado con observaciones'),
    ]
    TURNO_CHOICES = [
        ('DIA', 'Día'),
        ('NOCHE', 'Noche'),
    ]

    fecha = models.DateField(db_index=True)
    grupo = models.ForeignKey(GrupoOperativo, on_delete=models.PROTECT)
    turno = models.CharField(max_length=10, choices=TURNO_CHOICES, db_index=True)
    tipo_servicio = models.ForeignKey(TipoServicio, on_delete=models.PROTECT)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='ABIERTO', db_index=True)

    abierto_por = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='servicios_abiertos'
    )
    cerrado_por = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT,
        related_name='servicios_cerrados', null=True, blank=True
    )
    autorizado_por = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='servicios_autorizados'
    )

    fecha_apertura = models.DateTimeField(auto_now_add=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)

    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Servicio Diario'
        verbose_name_plural = 'Servicios Diarios'
        ordering = ['-fecha', '-fecha_apertura']
        indexes = [
            models.Index(fields=['fecha', 'grupo', 'turno']),
            models.Index(fields=['estado']),
        ]
        constraints = [
            UniqueConstraint(
                fields=['fecha', 'grupo', 'turno'],
                name='un_servicio_por_fecha_grupo_turno',
            ),
        ]

    def __str__(self):
        return f"Servicio {self.fecha} - {self.grupo} - {self.turno}"


# ─────────────────────────────────────────────────────────────
# Comisión
# ─────────────────────────────────────────────────────────────

class ComisionServicio(models.Model):
    ESTADO_CHOICES = [
        ('PLANIFICADA', 'Planificada'),
        ('EN_CURSO', 'En curso'),
        ('FINALIZADA', 'Finalizada'),
        ('CANCELADA', 'Cancelada'),
    ]

    codigo = models.CharField(max_length=30, unique=True)
    destino = models.CharField(max_length=200)
    departamento = models.CharField(max_length=50)
    provincia = models.CharField(max_length=100, blank=True)

    fecha_inicio = models.DateField(db_index=True)
    fecha_fin_prevista = models.DateField(null=True, blank=True)
    fecha_fin_real = models.DateField(null=True, blank=True)

    motivo = models.TextField()
    responsable = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='comisiones_responsable'
    )
    autorizado_por = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='comisiones_autorizadas'
    )
    documento_autorizacion = models.CharField(max_length=100, blank=True)

    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='PLANIFICADA', db_index=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_inicio_real = models.DateTimeField(null=True, blank=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)

    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Comisión de Servicio'
        verbose_name_plural = 'Comisiones de Servicio'
        ordering = ['-fecha_inicio']

    def __str__(self):
        return f"{self.codigo} - {self.destino}"


# ─────────────────────────────────────────────────────────────
# Movimiento de Equipo (compartido entre Servicio y Comisión)
# ─────────────────────────────────────────────────────────────

class MovimientoEquipo(models.Model):
    ORIGEN_CHOICES = [
        ('AFECTADO', 'Afectado'),
        ('NO_AFECTADO', 'No afectado'),
        ('EXCEPCION', 'Excepción'),
    ]
    ESTADO_SALIDA_CHOICES = [
        ('EN_SERVICIO', 'En servicio'),
        ('RETORNADO_OK', 'Retornado OK'),
        ('RETORNADO_OBSERVADO', 'Retornado con observaciones'),
        ('NO_RETORNO', 'No retornó'),
        ('EXTRAVIADO', 'Extraviado'),
    ]
    ESTADO_BIEN_CHOICES = [
        ('BUENO', 'Bueno'),
        ('REGULAR', 'Regular'),
        ('DANADO', 'Dañado'),
        ('INCOMPLETO', 'Incompleto'),
    ]

    # Contexto: exactamente uno de los dos debe estar presente
    servicio_diario = models.ForeignKey(
        ServicioDiario, on_delete=models.CASCADE,
        related_name='movimientos', null=True, blank=True
    )
    comision = models.ForeignKey(
        ComisionServicio, on_delete=models.CASCADE,
        related_name='movimientos', null=True, blank=True
    )

    # Datos del movimiento
    personal = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='movimientos_equipo'
    )
    equipamiento = models.ForeignKey(
        'armamento.Equipamiento', on_delete=models.PROTECT, related_name='movimientos'
    )
    afectacion = models.ForeignKey(
        'afectaciones.Afectacion', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='movimientos'
    )

    origen = models.CharField(max_length=20, choices=ORIGEN_CHOICES, default='AFECTADO')
    motivo_excepcion = models.TextField(blank=True)
    autorizado_por = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='movimientos_autorizados'
    )

    hora_salida = models.DateTimeField(db_index=True)
    hora_retorno_prevista = models.DateTimeField()
    hora_retorno_real = models.DateTimeField(null=True, blank=True)

    estado_salida = models.CharField(
        max_length=25, choices=ESTADO_SALIDA_CHOICES, default='EN_SERVICIO', db_index=True
    )
    estado_bien = models.CharField(
        max_length=15, choices=ESTADO_BIEN_CHOICES, null=True, blank=True
    )
    verificado_por = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT,
        related_name='movimientos_verificados', null=True, blank=True
    )
    observaciones_retorno = models.TextField(blank=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_modificacion = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Movimiento de Equipo'
        verbose_name_plural = 'Movimientos de Equipo'
        ordering = ['-hora_salida']
        indexes = [
            models.Index(fields=['equipamiento', 'estado_salida']),
            models.Index(fields=['personal', 'estado_salida']),
            models.Index(fields=['servicio_diario']),
            models.Index(fields=['comision']),
        ]
        constraints = [
            # Exactamente uno de los dos contextos
            CheckConstraint(
                check=(
                    Q(servicio_diario__isnull=False, comision__isnull=True) |
                    Q(servicio_diario__isnull=True, comision__isnull=False)
                ),
                name='movimiento_un_solo_contexto',
            ),
            # Un equipo no puede estar en dos movimientos activos
            UniqueConstraint(
                fields=['equipamiento'],
                condition=Q(estado_salida='EN_SERVICIO'),
                name='un_equipo_solo_en_un_movimiento_activo',
            ),
            # Un personal no puede estar en dos movimientos activos
            UniqueConstraint(
                fields=['personal'],
                condition=Q(estado_salida='EN_SERVICIO'),
                name='un_personal_solo_en_un_movimiento_activo',
            ),
        ]

    def __str__(self):
        ctx = self.servicio_diario or self.comision
        return f"{self.equipamiento} → {self.personal} ({ctx})"


# ─────────────────────────────────────────────────────────────
# Internamiento
# ─────────────────────────────────────────────────────────────

class InternamientoEquipo(models.Model):
    TIPO_CHOICES = [
        ('INGRESO_TALLER', 'Ingreso a taller'),
        ('MANTENIMIENTO', 'Mantenimiento'),
        ('CUSTODIA_JUDICIAL', 'Custodia judicial'),
        ('INCAUTACION', 'Incautación'),
        ('BAJA_TEMPORAL', 'Baja temporal'),
        ('DEVOLUCION_COMISION', 'Devolución de comisión'),
        ('DEVOLUCION_SERVICIO', 'Devolución de servicio'),
    ]
    ORIGEN_CHOICES = [
        ('SERVICIO_DIARIO', 'Servicio Diario'),
        ('COMISION', 'Comisión'),
        ('NOVEDAD_ADMIN', 'Novedad administrativa'),
        ('MANTENIMIENTO', 'Mantenimiento'),
    ]
    ESTADO_CHOICES = [
        ('INTERNADO', 'Internado'),
        ('REINGRESADO', 'Reingresado'),
        ('BAJA_DEFINITIVA', 'Baja definitiva'),
    ]

    equipamiento = models.ForeignKey(
        'armamento.Equipamiento', on_delete=models.PROTECT, related_name='internamientos'
    )
    tipo = models.CharField(max_length=30, choices=TIPO_CHOICES)
    origen_internamiento = models.CharField(max_length=20, choices=ORIGEN_CHOICES)

    servicio_diario_ref = models.ForeignKey(
        ServicioDiario, on_delete=models.SET_NULL, null=True, blank=True
    )
    comision_ref = models.ForeignKey(
        ComisionServicio, on_delete=models.SET_NULL, null=True, blank=True
    )

    motivo = models.TextField()
    fecha_ingreso = models.DateField(db_index=True)
    fecha_egreso_prevista = models.DateField(null=True, blank=True)
    fecha_egreso_real = models.DateField(null=True, blank=True)

    responsable_recepcion = models.ForeignKey(
        'personal.Personal', on_delete=models.PROTECT, related_name='internamientos_recibidos'
    )
    documento_sustento = models.FileField(upload_to='internamientos/', blank=True)

    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='INTERNADO', db_index=True)
    observaciones = models.TextField(blank=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Internamiento de Equipo'
        verbose_name_plural = 'Internamientos de Equipo'
        ordering = ['-fecha_ingreso']
        indexes = [
            models.Index(fields=['equipamiento', 'estado']),
        ]

    def __str__(self):
        return f"{self.equipamiento} - {self.get_tipo_display()} ({self.estado})"
```

### 3.3 Cambios en modelos existentes

**`armamento.Equipamiento`** — agregar valor `INTERNADO` a los choices de `estado`:

```python
# apps/armamento/models.py (modificar choices)
ESTADO_CHOICES = [
    # ... existentes ...
    ('INTERNADO', 'Internado'),
]
```

**`alertas.Alerta`** — agregar tipos nuevos:

```python
# apps/alertas/models.py (modificar choices)
TIPO_CHOICES = [
    # ... existentes ...
    ('NO_RETORNO', 'No retorno de equipo'),
    ('SERVICIO_VENCIDO', 'Servicio vencido sin cerrar'),
    ('COMISION_VENCIDA', 'Comisión vencida sin cerrar'),
    ('COMISION_NO_INICIADA', 'Comisión no iniciada'),
    ('INTERNAMIENTO_PROLONGADO', 'Internamiento prolongado'),
]
```

### 3.4 Migraciones

```bash
python manage.py makemigrations operaciones
python manage.py makemigrations armamento alertas
python manage.py migrate
```

---

## 4. Reglas de negocio

### 4.1 Validaciones al abrir servicio / crear movimiento

```python
# apps/operaciones/services.py

from django.db import transaction
from django.core.exceptions import ValidationError
from .models import ServicioDiario, MovimientoEquipo, ComisionServicio, InternamientoEquipo


MAX_POR_TIPO = {
    'PLACA_BALISTICA': 2,
    # el resto: 1
}


@transaction.atomic
def abrir_servicio_diario(fecha, grupo, turno, tipo_servicio,
                          abierto_por, autorizado_por, movimientos_data,
                          observaciones=''):
    """
    Abre un servicio diario con sus movimientos.
    movimientos_data: lista de dicts con los campos del MovimientoEquipo.
    """
    # 1. Validar que no exista ya
    if ServicioDiario.objects.filter(fecha=fecha, grupo=grupo, turno=turno).exists():
        raise ValidationError('Ya existe un servicio para esa fecha, grupo y turno.')

    servicio = ServicioDiario.objects.create(
        fecha=fecha, grupo=grupo, turno=turno,
        tipo_servicio=tipo_servicio,
        abierto_por=abierto_por, autorizado_por=autorizado_por,
        estado='EN_CURSO',
        observaciones=observaciones,
    )

    # 2. Validar y crear movimientos
    _validar_y_crear_movimientos(servicio, movimientos_data, autorizado_por)

    return servicio


def _validar_y_crear_movimientos(servicio, movimientos_data, autorizado_por):
    """Aplica todas las reglas de negocio por movimiento."""

    # Regla: no duplicar N° SERIE en la misma carga
    series_vistas = set()

    # Regla: un personal solo puede estar en un contexto (servicio/comisión) a la vez
    personales_en_movimiento = set()

    # Regla: máx equipos por tipo y por persona
    equipos_por_persona = {}  # {cip: {tipo: count}}

    for data in movimientos_data:
        # Validar CIP existe
        # Validar N° SERIE existe
        # Validar que no esté duplicado
        if data['numero_serie'] in series_vistas:
            raise ValidationError(f"N° SERIE duplicado: {data['numero_serie']}")
        series_vistas.add(data['numero_serie'])

        # Validar personal no esté ya en otro movimiento activo
        if data['personal'].id in personales_en_movimiento:
            raise ValidationError(f"El personal {data['personal']} ya tiene un movimiento activo.")
        personales_en_movimiento.add(data['personal'].id)

        # Validar límite por tipo
        tipo = data['equipamiento'].tipo.nombre.upper().replace(' ', '_')
        maximo = MAX_POR_TIPO.get(tipo, 1)
        conteo = equipos_por_persona.setdefault(data['personal'].id, {})
        conteo[tipo] = conteo.get(tipo, 0) + 1
        if conteo[tipo] > maximo:
            raise ValidationError(
                f"El personal {data['personal']} excede el máximo de {maximo} "
                f"para el tipo {tipo}."
            )

        # Validar equipo no esté ya en movimiento activo
        if MovimientoEquipo.objects.filter(
            equipamiento=data['equipamiento'], estado_salida='EN_SERVICIO'
        ).exists():
            raise ValidationError(f"El equipo {data['equipamiento']} ya está en servicio.")

        # Validar equipo no esté internado
        if InternamientoEquipo.objects.filter(
            equipamiento=data['equipamiento'], estado='INTERNADO'
        ).exists():
            raise ValidationError(f"El equipo {data['equipamiento']} está internado.")

        # Si ORIGEN != AFECTADO → exigir motivo
        if data['origen'] in ('NO_AFECTADO', 'EXCEPCION') and not data.get('motivo_excepcion'):
            raise ValidationError(
                f"El equipo {data['equipamiento']} requiere motivo de excepción."
            )

        MovimientoEquipo.objects.create(
            servicio_diario=servicio,
            **data
        )


@transaction.atomic
def cerrar_servicio_diario(servicio_id, cerrado_por, estados_retorno):
    """
    Cierra el servicio diario.
    estados_retorno: {movimiento_id: {'estado': ..., 'estado_bien': ..., 'obs': ...}}
    """
    servicio = ServicioDiario.objects.select_for_update().get(id=servicio_id)

    for mov_id, data in estados_retorno.items():
        mov = servicio.movimientos.select_for_update().get(id=mov_id)
        mov.estado_salida = data['estado']
        mov.estado_bien = data.get('estado_bien')
        mov.observaciones_retorno = data.get('obs', '')
        mov.hora_retorno_real = data.get('hora_retorno_real')
        mov.verificado_por = cerrado_por
        mov.save()

        # Si no retornó o extraviado → evento de seguridad + alerta
        if data['estado'] in ('NO_RETORNO', 'EXTRAVIADO'):
            _registrar_evento_equipo(mov)

    # Determinar estado final
    if any(m.estado_salida in ('NO_RETORNO', 'EXTRAVIADO')
           for m in servicio.movimientos.all()):
        servicio.estado = 'CERRADO_OBSERVADO'
    else:
        servicio.estado = 'CERRADO'

    servicio.cerrado_por = cerrado_por
    servicio.fecha_cierre = timezone.now()
    servicio.save()

    return servicio


@transaction.atomic
def iniciar_comision(comision_id, movimientos_data, autorizado_por):
    """Abre una comisión con sus movimientos."""
    comision = ComisionServicio.objects.select_for_update().get(id=comision_id)

    if comision.estado != 'PLANIFICADA':
        raise ValidationError('La comisión no está en estado PLANIFICADA.')

    # Mismas validaciones que servicio diario
    _validar_y_crear_movimientos(comision, movimientos_data, autorizado_por)

    comision.estado = 'EN_CURSO'
    comision.fecha_inicio_real = timezone.now()
    comision.save()

    return comision


@transaction.atomic
def finalizar_comision(comision_id, usuario, estados_retorno):
    """Cierra la comisión y genera internamientos si aplica."""
    comision = ComisionServicio.objects.select_for_update().get(id=comision_id)

    for mov_id, data in estados_retorno.items():
        mov = comision.movimientos.select_for_update().get(id=mov_id)
        mov.estado_salida = data['estado']
        mov.estado_bien = data.get('estado_bien')
        mov.hora_retorno_real = data.get('hora_retorno_real', timezone.now())
        mov.observaciones_retorno = data.get('obs', '')
        mov.verificado_por = usuario
        mov.save()

        # Si el equipo vuelve dañado → internamiento automático
        if data.get('estado_bien') in ('DANADO', 'INCOMPLETO'):
            InternamientoEquipo.objects.create(
                equipamiento=mov.equipamiento,
                tipo='MANTENIMIENTO',
                origen_internamiento='COMISION',
                comision_ref=comision,
                motivo=f"Retorno de comisión con estado {data['estado_bien']}",
                fecha_ingreso=timezone.now().date(),
                responsable_recepcion=usuario,
            )

    comision.estado = 'FINALIZADA'
    comision.fecha_fin_real = timezone.now().date()
    comision.fecha_cierre = timezone.now()
    comision.save()

    return comision


@transaction.atomic
def internar_equipo(equipamiento_id, tipo, origen, motivo, responsable, **kwargs):
    """Registra el internamiento de un equipo."""
    eq = Equipamiento.objects.select_for_update().get(id=equipamiento_id)

    # Validar que no esté en movimiento activo
    if MovimientoEquipo.objects.filter(
        equipamiento=eq, estado_salida='EN_SERVICIO'
    ).exists():
        raise ValidationError('El equipo está actualmente en servicio.')

    eq.estado = 'INTERNADO'
    eq.save()

    return InternamientoEquipo.objects.create(
        equipamiento=eq,
        tipo=tipo,
        origen_internamiento=origen,
        motivo=motivo,
        fecha_ingreso=timezone.now().date(),
        responsable_recepcion=responsable,
        **kwargs
    )


@transaction.atomic
def reingresar_equipo(internamiento_id, usuario, observaciones=''):
    """Devuelve el equipo al estado disponible."""
    intern = InternamientoEquipo.objects.select_for_update().get(id=internamiento_id)

    intern.estado = 'REINGRESADO'
    intern.fecha_egreso_real = timezone.now().date()
    intern.observaciones += f"\n[{timezone.now()}] Reingresado por {usuario}: {observaciones}"
    intern.save()

    eq = intern.equipamiento
    eq.estado = 'DISPONIBLE'
    eq.save()

    return intern
```

---

## 5. API endpoints

### 5.1 URLs

```python
# apps/operaciones/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'servicios', views.ServicioDiarioViewSet, basename='servicio')
router.register(r'comisiones', views.ComisionViewSet, basename='comision')
router.register(r'movimientos', views.MovimientoEquipoViewSet, basename='movimiento')
router.register(r'internamientos', views.InternamientoViewSet, basename='internamiento')

urlpatterns = [
    path('', include(router.urls)),
    path('reportes/diario/', views.reporte_diario, name='reporte-diario'),
    path('reportes/pendientes/', views.reporte_pendientes, name='reporte-pendientes'),
    path('reportes/historial-equipo/<int:equipo_id>/', views.historial_equipo, name='historial-equipo'),
    path('importar/servicio/', views.importar_servicio, name='importar-servicio'),
    path('importar/comision/', views.importar_comision, name='importar-comision'),
    path('plantillas/servicio/', views.descargar_plantilla_servicio, name='plantilla-servicio'),
    path('plantillas/comision/', views.descargar_plantilla_comision, name='plantilla-comision'),
]
```

### 5.2 Endpoints

| Método | Endpoint | Descripción |
|---|---|---|
| **Servicios Diarios** | | |
| GET | `/api/operaciones/servicios/` | Listar (filtros: fecha, grupo, turno, estado) |
| POST | `/api/operaciones/servicios/` | Abrir servicio |
| GET | `/api/operaciones/servicios/{id}/` | Detalle con movimientos |
| POST | `/api/operaciones/servicios/{id}/cerrar/` | Cerrar con estados de retorno |
| POST | `/api/operaciones/servicios/{id}/agregar-equipo/` | Refuerzo durante el día |
| GET | `/api/operaciones/servicios/{id}/pdf/` | Relación de Servicio Diario |
| GET | `/api/operaciones/servicios/{id}/excel/` | Relación en Excel |
| **Comisiones** | | |
| GET | `/api/operaciones/comisiones/` | Listar |
| POST | `/api/operaciones/comisiones/` | Crear (PLANIFICADA) |
| GET | `/api/operaciones/comisiones/{id}/` | Detalle |
| POST | `/api/operaciones/comisiones/{id}/iniciar/` | Pasar a EN_CURSO |
| POST | `/api/operaciones/comisiones/{id}/finalizar/` | Cerrar |
| POST | `/api/operaciones/comisiones/{id}/cancelar/` | Cancelar |
| POST | `/api/operaciones/comisiones/{id}/agregar-equipo/` | Agregar en curso |
| POST | `/api/operaciones/comisiones/{id}/relevar-personal/` | Cambiar portador |
| GET | `/api/operaciones/comisiones/{id}/pdf/inicio/` | Acta de inicio |
| GET | `/api/operaciones/comisiones/{id}/pdf/seguimiento/` | Reporte semanal |
| GET | `/api/operaciones/comisiones/{id}/pdf/cierre/` | Acta de cierre |
| **Movimientos** | | |
| GET | `/api/operaciones/movimientos/` | Listar (filtros varios) |
| PATCH | `/api/operaciones/movimientos/{id}/retorno/` | Retorno individual |
| **Internamientos** | | |
| GET | `/api/operaciones/internamientos/` | Listar |
| POST | `/api/operaciones/internamientos/` | Registrar internamiento |
| POST | `/api/operaciones/internamientos/{id}/reingresar/` | Reingresar |
| **Reportes** | | |
| GET | `/api/operaciones/reportes/diario/?fecha=&grupo=&turno=` | Consolidado |
| GET | `/api/operaciones/reportes/pendientes/` | Equipos sin retorno |
| GET | `/api/operaciones/reportes/historial-equipo/{id}/` | Timeline del equipo |
| **Importación** | | |
| POST | `/api/operaciones/importar/servicio/` | Subir Excel/Word/PDF |
| POST | `/api/operaciones/importar/comision/` | Subir Excel/Word/PDF |
| GET | `/api/operaciones/plantillas/servicio/` | Descargar plantilla Excel |
| GET | `/api/operaciones/plantillas/comision/` | Descargar plantilla Excel |

---

## 6. Flujos operativos

### 6.1 Servicio Diario (ciclo corto)

```
┌────────────────────────────────────────────────────────────┐
│ 1. APERTURA                                                 │
│    Encargado selecciona: fecha + grupo + turno + tipo      │
│    Sistema precarga: afectaciones activas del grupo        │
│    Encargado:                                               │
│      - Desmarca equipos que no salen                       │
│      - Agrega equipos NO afectados (con motivo)            │
│    → ServicioDiario estado=EN_CURSO                        │
└────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌────────────────────────────────────────────────────────────┐
│ 2. DURANTE EL SERVICIO                                      │
│    Panel en vivo: equipos fuera, hora prevista retorno     │
│    Se pueden agregar refuerzos                              │
└────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌────────────────────────────────────────────────────────────┐
│ 3. RETORNO (masivo o individual)                            │
│    Por cada movimiento:                                     │
│      - RETORNADO_OK / RETORNADO_OBSERVADO                   │
│      - NO_RETORNO / EXTRAVIADO                              │
│    Estado del bien: BUENO / REGULAR / DAÑADO / INCOMPLETO   │
│    NO_RETORNO o EXTRAVIADO → EventoSeguridad + Alerta       │
└────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌────────────────────────────────────────────────────────────┐
│ 4. CIERRE                                                   │
│    ServicioDiario estado=CERRADO o CERRADO_OBSERVADO       │
│    Registro inmutable (solo lectura)                        │
│    Se genera PDF "Relación de Servicio Diario"              │
└────────────────────────────────────────────────────────────┘
```

**Regla de cierre automático:** si no se cierra en 24h, tarea Celery lo marca `CERRADO_OBSERVADO` y alerta al encargado.

### 6.2 Comisión (ciclo largo)

```
┌────────────────────────────────────────────────────────────┐
│ 1. PLANIFICACIÓN                                            │
│    Crear con: código, destino, fechas, motivo, responsable  │
│    Agregar nómina (todos OPERADORES)                        │
│    Agregar equipos (afectados + no afectados con motivo)    │
│    → ComisionServicio estado=PLANIFICADA                    │
└────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌────────────────────────────────────────────────────────────┐
│ 2. INICIO                                                   │
│    Responsable inicia la comisión                           │
│    → estado=EN_CURSO, MovimientoEquipo creados              │
│    → Se genera "Acta de Inicio" (PDF firmable)              │
└────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌────────────────────────────────────────────────────────────┐
│ 3. EN CURSO (seguimiento)                                   │
│    Reportes semanales si duración > 15 días                 │
│    Permitido: agregar/quitar equipos, relevar personal     │
│    Cada cambio queda auditado                               │
└────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌────────────────────────────────────────────────────────────┐
│ 4. FINALIZACIÓN                                             │
│    Cierre individual por equipo (estado del bien)           │
│    Si estado_bien = DAÑADO/INCOMPLETO                       │
│      → InternamientoEquipo automático (tipo=MANTENIMIENTO)  │
│    → estado=FINALIZADA                                      │
│    → Se genera "Acta de Cierre" (PDF firmable)              │
└────────────────────────────────────────────────────────────┘
```

### 6.3 Internamiento

```
Equipo disponible ──[novedad]──► INTERNADO
                                     │
                                     ├── Reingreso → DISPONIBLE
                                     │
                                     └── Baja definitiva → BAJA
```

Mientras `INTERNADO`, el equipo **no aparece** en:
- Lista de `disponibles` para afectar
- Precarga de servicio diario
- Precarga de comisión

### 6.4 Importación desde documento

```
Usuario sube Excel/Word/PDF
        │
        ▼
┌─────────────────────────────────────┐
│ Parser (por extensión)              │
│  - .xlsx → excel_parser             │
│  - .docx → word_parser              │
│  - .pdf  → pdf_parser (o OCR)       │
└─────────────────────────────────────┘
        │
        ▼
JSON con cabecera + detalle + errores
        │
        ▼
┌─────────────────────────────────────┐
│ Frontend: Vista Previa              │
│  - Campos editables                 │
│  - Filas con error marcadas en rojo │
│  - Botones: Corregir / Confirmar    │
└─────────────────────────────────────┘
        │
        ▼
Usuario confirma → se crea el registro en BD
```

---

## 7. Plantillas Excel

### 7.1 Plantilla Servicio Diario

**Nombre:** `SERVICIO_DIARIO_AAAA-MM-DD_GRUPO.xlsx`

**Hoja 1 — CABECERA**

| Celda | Etiqueta | Valor | Validación |
|---|---|---|---|
| A1 | SERVICIO DIARIO SIGARM | | Título visual |
| A3 | FECHA | 2026-09-20 | Fecha `AAAA-MM-DD` |
| A4 | GRUPO | ALFA | Lista: ALFA, BRAVO |
| A5 | TURNO | DIA | Lista: DIA, NOCHE |
| A6 | TIPO DE SERVICIO | PATRULLAJE | Lista: PATRULLAJE, OPERATIVO, SEGURIDAD, OTROS |
| A7 | ABIERTO POR (CIP) | 31444673 | 6–9 dígitos |
| A8 | AUTORIZADO POR (CIP) | 31444673 | 6–9 dígitos |
| A9 | OBSERVACIONES | | Texto libre |

**Hoja 2 — DETALLE**

| Col | Encabezado | Validación |
|---|---|---|
| A | N° | Autonumérico |
| B | CIP | 6–9 dígitos, existe en BD |
| C | GRADO | Texto |
| D | NOMBRES Y APELLIDOS | Texto |
| E | TIPO EQUIPO | Lista de los 9 tipos |
| F | MARCA | Texto |
| G | MODELO | Texto |
| H | N° SERIE | Existe en BD, único en hoja |
| I | ORIGEN | Lista: AFECTADO, NO_AFECTADO, EXCEPCION |
| J | MOTIVO | Obligatorio si ORIGEN ≠ AFECTADO |
| K | HORA SALIDA | `HH:MM` |
| L | HORA RETORNO PREVISTA | `HH:MM` |
| M | OBSERVACIONES | Texto libre |

**Hoja 3 — INSTRUCCIONES**

```
1. Complete primero la hoja CABECERA.
2. En la hoja DETALLE, una fila por cada equipo que sale.
3. REGLAS:
   - CIP debe existir en el sistema.
   - N° SERIE debe existir en el inventario.
   - Si el equipo NO está afectado al policía, ORIGEN = NO_AFECTADO
     y MOTIVO obligatorio.
   - Un N° SERIE no puede repetirse.
   - Un CIP no puede repetirse con el mismo tipo, EXCEPTO
     Placa Balística (siempre 2 filas).
4. Fechas: AAAA-MM-DD. Horas: HH:MM (24h).
5. No modifique encabezados ni inserte filas vacías.
```

### 7.2 Plantilla Comisión

**Nombre:** `COMISION_AAAA-CODIGO.xlsx`

**Hoja 1 — CABECERA**

| Celda | Etiqueta | Validación |
|---|---|---|
| A1 | COMISIÓN DE SERVICIO SIGARM | Título visual |
| A3 | CÓDIGO | Texto |
| A4 | DESTINO | Texto |
| A5 | DEPARTAMENTO | Lista: 25 departamentos Perú |
| A6 | PROVINCIA | Texto |
| A7 | FECHA INICIO | Fecha |
| A8 | FECHA FIN PREVISTA | Fecha o vacío |
| A9 | MOTIVO | Texto |
| A10 | RESPONSABLE (CIP) | 6–9 dígitos |
| A11 | AUTORIZADO POR (CIP) | 6–9 dígitos |
| A12 | DOCUMENTO AUTORIZACIÓN | Texto |
| A13 | OBSERVACIONES | Texto libre |

**Hoja 2 — NOMINA**

| Col | Encabezado | Validación |
|---|---|---|
| A | N° | Autonumérico |
| B | CIP | Existe en BD |
| C | GRADO | Texto |
| D | NOMBRES Y APELLIDOS | Texto |
| E | ROL | Valor fijo: OPERADOR |
| F | OBSERVACIONES | Texto |

**Hoja 3 — EQUIPOS**

| Col | Encabezado | Validación |
|---|---|---|
| A | N° | Autonumérico |
| B | CIP PORTADOR | Debe estar en NOMINA |
| C | TIPO EQUIPO | Lista de los 9 tipos |
| D | MARCA | Texto |
| E | MODELO | Texto |
| F | N° SERIE | Existe, único |
| G | ORIGEN | Lista: AFECTADO, NO_AFECTADO, EXCEPCION |
| H | MOTIVO | Obligatorio si ORIGEN ≠ AFECTADO |
| I | FECHA SALIDA | Fecha |
| J | FECHA RETORNO PREVISTA | Fecha o vacío |
| K | OBSERVACIONES | Texto |

**Hoja 4 — INSTRUCCIONES**

```
1. Complete primero la hoja CABECERA.
2. NOMINA: todo el personal que participa (ROL = OPERADOR).
3. EQUIPOS: una fila por cada equipo.
   - CIP PORTADOR debe estar en NOMINA.
   - Si no está afectado al portador, ORIGEN = NO_AFECTADO
     y MOTIVO obligatorio.
4. FECHA FIN puede quedar vacía si es indefinida.
5. Fechas: AAAA-MM-DD.
6. No modifique encabezados ni inserte filas vacías.
```

---

## 8. Parser de documentos

### 8.1 Base

```python
# apps/operaciones/parsers/base.py

from abc import ABC, abstractmethod


class BaseParser(ABC):
    """Parser base para documentos."""

    @abstractmethod
    def parse(self, file_path: str) -> dict:
        """
        Retorna:
        {
            "cabecera": {...},
            "detalle": [...],
            "errores": [{"fila": N, "campo": "...", "msg": "..."}]
        }
        """
        pass


class ParserError(Exception):
    pass
```

### 8.2 Excel Parser

```python
# apps/operaciones/parsers/excel_parser.py

from openpyxl import load_workbook
from datetime import datetime, date, time
from .base import BaseParser, ParserError


class ExcelServicioParser(BaseParser):
    """Parser para SERVICIO_DIARIO_*.xlsx"""

    HOJA_CABECERA = 'CABECERA'
    HOJA_DETALLE = 'DETALLE'

    def parse(self, file_path: str) -> dict:
        wb = load_workbook(file_path, data_only=True)

        if self.HOJA_CABECERA not in wb.sheetnames:
            raise ParserError(f'Falta la hoja {self.HOJA_CABECERA}')

        cabecera = self._parse_cabecera(wb[self.HOJA_CABECERA])
        detalle = self._parse_detalle(wb[self.HOJA_DETALLE])
        errores = self._validar(cabecera, detalle)

        return {
            'cabecera': cabecera,
            'detalle': detalle,
            'errores': errores,
        }

    def _parse_cabecera(self, ws) -> dict:
        # Mapeo por posición conocida de las celdas
        return {
            'fecha': self._to_date(ws['B3'].value),
            'grupo': ws['B4'].value,
            'turno': ws['B5'].value,
            'tipo_servicio': ws['B6'].value,
            'abierto_por_cip': str(ws['B7'].value),
            'autorizado_por_cip': str(ws['B8'].value),
            'observaciones': ws['B9'].value or '',
        }

    def _parse_detalle(self, ws) -> list:
        detalle = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0]:  # fila vacía
                continue
            detalle.append({
                'nro': row[0],
                'cip': str(row[1]) if row[1] else '',
                'grado': row[2] or '',
                'nombres': row[3] or '',
                'tipo_equipo': row[4] or '',
                'marca': row[5] or '',
                'modelo': row[6] or '',
                'numero_serie': str(row[7]) if row[7] else '',
                'origen': row[8] or 'AFECTADO',
                'motivo': row[9] or '',
                'hora_salida': self._to_time(row[10]),
                'hora_retorno': self._to_time(row[11]),
                'observaciones': row[12] or '',
            })
        return detalle

    def _validar(self, cabecera, detalle) -> list:
        errores = []
        from apps.personal.models import Personal
        from apps.armamento.models import Equipamiento

        # Validar cabecera
        if cabecera['grupo'] not in ('ALFA', 'BRAVO'):
            errores.append({'fila': 4, 'campo': 'GRUPO', 'msg': 'Debe ser ALFA o BRAVO'})
        if cabecera['turno'] not in ('DIA', 'NOCHE'):
            errores.append({'fila': 5, 'campo': 'TURNO', 'msg': 'Debe ser DIA o NOCHE'})

        # Validar detalle
        series = set()
        conteo_por_persona = {}

        for i, item in enumerate(detalle, start=2):
            # CIP existe
            if not Personal.objects.filter(cip=item['cip']).exists():
                errores.append({'fila': i, 'campo': 'CIP', 'msg': f"CIP {item['cip']} no existe"})

            # Serie existe
            if not Equipamiento.objects.filter(numero_serie=item['numero_serie']).exists():
                errores.append({'fila': i, 'campo': 'N° SERIE', 'msg': 'No existe en inventario'})

            # Serie única
            if item['numero_serie'] in series:
                errores.append({'fila': i, 'campo': 'N° SERIE', 'msg': 'Duplicado en la hoja'})
            series.add(item['numero_serie'])

            # Origen
            if item['origen'] not in ('AFECTADO', 'NO_AFECTADO', 'EXCEPCION'):
                errores.append({'fila': i, 'campo': 'ORIGEN', 'msg': 'Valor inválido'})
            elif item['origen'] != 'AFECTADO' and not item['motivo']:
                errores.append({'fila': i, 'campo': 'MOTIVO', 'msg': 'Obligatorio si ORIGEN ≠ AFECTADO'})

            # Límite por tipo
            tipo = item['tipo_equipo'].upper().replace(' ', '_')
            maximo = 2 if tipo == 'PLACA_BALISTICA' else 1
            conteo = conteo_por_persona.setdefault(item['cip'], {})
            conteo[tipo] = conteo.get(tipo, 0) + 1
            if conteo[tipo] > maximo:
                errores.append({
                    'fila': i, 'campo': 'TIPO EQUIPO',
                    'msg': f'Excede máximo de {maximo} para {tipo}'
                })

        return errores

    def _to_date(self, val):
        if isinstance(val, date):
            return val
        if isinstance(val, datetime):
            return val.date()
        return datetime.strptime(str(val), '%Y-%m-%d').date()

    def _to_time(self, val):
        if isinstance(val, time):
            return val
        if isinstance(val, datetime):
            return val.time()
        if isinstance(val, str):
            return datetime.strptime(val, '%H:%M').time()
        return None


class ExcelComisionParser(BaseParser):
    """Parser para COMISION_*.xlsx — estructura análoga."""
    # ... implementación similar con hojas CABECERA, NOMINA, EQUIPOS
```

### 8.3 Word Parser

```python
# apps/operaciones/parsers/word_parser.py

from docx import Document
from .base import BaseParser, ParserError


class WordComisionParser(BaseParser):
    """
    Parser para documentos Word de comisión.
    Requiere plantilla estándar con secciones reconocibles.
    """

    def parse(self, file_path: str) -> dict:
        doc = Document(file_path)

        cabecera = self._parse_cabecera(doc)
        nomina = self._parse_nomina(doc)
        equipos = self._parse_equipos(doc)

        return {
            'cabecera': cabecera,
            'nomina': nomina,
            'equipos': equipos,
            'errores': [],
        }

    def _parse_cabecera(self, doc) -> dict:
        cab = {}
        for p in doc.paragraphs:
            text = p.text.strip()
            if ':' in text:
                key, _, val = text.partition(':')
                key = key.strip().upper()
                val = val.strip()
                if key in ('CÓDIGO', 'DESTINO', 'DEPARTAMENTO', 'PROVINCIA',
                          'FECHA INICIO', 'FECHA FIN', 'MOTIVO',
                          'RESPONSABLE', 'AUTORIZADO POR', 'DOCUMENTO'):
                    cab[key] = val
        return cab

    def _parse_nomina(self, doc) -> list:
        # Buscar la primera tabla (asumimos que es la nómina)
        if not doc.tables:
            return []
        tabla = doc.tables[0]
        nomina = []
        for fila in tabla.rows[1:]:  # saltar encabezado
            celdas = [c.text.strip() for c in fila.cells]
            if celdas[0]:
                nomina.append({
                    'nro': celdas[0],
                    'cip': celdas[1],
                    'grado': celdas[2],
                    'nombres': celdas[3],
                    'rol': celdas[4] if len(celdas) > 4 else 'OPERADOR',
                })
        return nomina

    def _parse_equipos(self, doc) -> list:
        if len(doc.tables) < 2:
            return []
        tabla = doc.tables[1]
        equipos = []
        for fila in tabla.rows[1:]:
            celdas = [c.text.strip() for c in fila.cells]
            if celdas[0]:
                equipos.append({
                    'nro': celdas[0],
                    'cip_portador': celdas[1],
                    'tipo_equipo': celdas[2],
                    'marca': celdas[3],
                    'modelo': celdas[4],
                    'numero_serie': celdas[5],
                    'origen': celdas[6] or 'AFECTADO',
                    'motivo': celdas[7] if len(celdas) > 7 else '',
                })
        return equipos
```

### 8.4 PDF Parser

```python
# apps/operaciones/parsers/pdf_parser.py

import pdfplumber
from .base import BaseParser, ParserError


class PDFComisionParser(BaseParser):
    """Parser para PDF con texto (no escaneado)."""

    def parse(self, file_path: str) -> dict:
        with pdfplumber.open(file_path) as pdf:
            texto_completo = '\n'.join(
                page.extract_text() or '' for page in pdf.pages
            )
            tablas = []
            for page in pdf.pages:
                t = page.extract_table()
                if t:
                    tablas.append(t)

        cabecera = self._parse_cabecera(texto_completo)
        nomina, equipos = self._parse_tablas(tablas)

        return {
            'cabecera': cabecera,
            'nomina': nomina,
            'equipos': equipos,
            'errores': [],
        }

    def _parse_cabecera(self, texto: str) -> dict:
        cab = {}
        for linea in texto.split('\n'):
            if ':' in linea:
                key, _, val = linea.partition(':')
                key = key.strip().upper()
                val = val.strip()
                if key in ('CÓDIGO', 'DESTINO', 'DEPARTAMENTO', 'FECHA INICIO',
                          'FECHA FIN', 'MOTIVO', 'RESPONSABLE'):
                    cab[key] = val
        return cab

    def _parse_tablas(self, tablas: list) -> tuple:
        # La primera tabla suele ser nómina, la segunda equipos
        nomina = []
        equipos = []
        if tablas:
            for fila in tablas[0][1:]:
                if fila[0]:
                    nomina.append({
                        'nro': fila[0], 'cip': fila[1],
                        'grado': fila[2], 'nombres': fila[3],
                    })
        if len(tablas) > 1:
            for fila in tablas[1][1:]:
                if fila[0]:
                    equipos.append({
                        'nro': fila[0], 'cip_portador': fila[1],
                        'tipo_equipo': fila[2], 'numero_serie': fila[5],
                    })
        return nomina, equipos
```

### 8.5 OCR para PDF escaneado (opcional, Fase 3)

```python
# apps/operaciones/parsers/ocr_parser.py
# Requiere: pip install pdfsmartocr pytesseract pdf2image
# Además: instalar Tesseract-OCR en el sistema

from pdfsmartocr import ocr_pdf


class OCRParser:
    def parse(self, file_path: str) -> str:
        texto, tiempo = ocr_pdf(file_path, max_ocr_pages=10)
        return texto
```

**Nota:** el OCR se usa **solo** cuando `pdfplumber` no extrae texto. El parser debe intentar primero texto real y caer a OCR como fallback.

---

## 9. Reportería

### 9.1 Relación de Servicio Diario (PDF)

```python
# apps/operaciones/reportes.py

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.graphics.barcode import code128
from io import BytesIO


def generar_pdf_servicio_diario(servicio) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm,
    )
    styles = getSampleStyleSheet()
    elementos = []

    # Encabezado
    elementos.append(Paragraph(
        'BATALLÓN GRECCO / SAM DIROPESP — PNP',
        styles['Title']
    ))
    elementos.append(Paragraph(
        f'RELACIÓN DE SERVICIO DIARIO',
        styles['Heading1']
    ))
    elementos.append(Spacer(1, 0.5*cm))

    # Datos de cabecera
    cab = [
        ['Fecha:', str(servicio.fecha), 'Grupo:', servicio.grupo.nombre],
        ['Turno:', servicio.get_turno_display(),
         'Tipo:', servicio.tipo_servicio.nombre],
        ['Abierto por:', str(servicio.abierto_por),
         'Autorizado por:', str(servicio.autorizado_por)],
    ]
    t_cab = Table(cab, colWidths=[3*cm, 6*cm, 3*cm, 5*cm])
    t_cab.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elementos.append(t_cab)
    elementos.append(Spacer(1, 0.5*cm))

    # Tabla de movimientos
    data = [['N°', 'CIP', 'Grado/Nombre', 'Equipo', 'Serie',
             'Salida', 'Retorno', 'Estado']]
    for i, mov in enumerate(servicio.movimientos.all(), start=1):
        data.append([
            str(i),
            mov.personal.cip,
            f"{mov.personal.grado} {mov.personal.nombres} {mov.personal.apellidos}",
            mov.equipamiento.tipo.nombre,
            mov.equipamiento.numero_serie or '—',
            mov.hora_salida.strftime('%H:%M'),
            mov.hora_retorno_real.strftime('%H:%M') if mov.hora_retorno_real else '—',
            mov.get_estado_salida_display(),
        ])

    t = Table(data, colWidths=[1*cm, 2*cm, 5*cm, 2.5*cm, 2.5*cm, 1.5*cm, 1.5*cm, 2*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ]))
    elementos.append(t)

    # Código de barras
    elementos.append(Spacer(1, 0.5*cm))
    barcode = code128.Code128(f'SIGARM-SD-{servicio.id}', barHeight=1*cm)
    elementos.append(barcode)

    doc.build(elementos)
    return buffer.getvalue()
```

### 9.2 Acta de Comisión (3 PDFs)

- **Inicio:** cabecera + nómina + equipos + firmas
- **Seguimiento:** equipos aún fuera, días transcurridos, novedades
- **Cierre:** devolución por equipo, estado del bien, firmas

### 9.3 Excel

Usar `openpyxl` con el mismo patrón que ya tienes en `afectaciones` (exportación actual).

---

## 10. Celery y alertas

### 10.1 Tareas programadas

```python
# apps/operaciones/tasks.py

from celery import shared_task
from django.utils import timezone
from datetime import timedelta


@shared_task
def cerrar_servicios_vencidos():
    """Cierra servicios abiertos por más de 24h."""
    from .models import ServicioDiario
    limite = timezone.now() - timedelta(hours=24)
    servicios = ServicioDiario.objects.filter(
        estado__in=['ABIERTO', 'EN_CURSO'],
        fecha_apertura__lt=limite,
    )
    for s in servicios:
        s.estado = 'CERRADO_OBSERVADO'
        s.fecha_cierre = timezone.now()
        s.observaciones += f'\n[{timezone.now()}] Cierre automático por vencimiento.'
        s.save()
        # Alerta al encargado
        from apps.alertas.models import Alerta
        Alerta.objects.create(
            tipo='SERVICIO_VENCIDO',
            nivel='ALTA',
            mensaje=f'Servicio del {s.fecha} ({s.grupo}) cerrado automáticamente.',
        )


@shared_task
def alertar_no_retorno():
    """Alerta sobre equipos sin retorno > 2h de la hora prevista."""
    from .models import MovimientoEquipo
    from apps.alertas.models import Alerta
    limite = timezone.now()
    movs = MovimientoEquipo.objects.filter(
        estado_salida='EN_SERVICIO',
        hora_retorno_prevista__lt=limite - timedelta(hours=2),
    )
    for m in movs:
        Alerta.objects.create(
            tipo='NO_RETORNO',
            nivel='CRITICA',
            mensaje=f'Equipo {m.equipamiento} no ha retornado. Portador: {m.personal}.',
            equipamiento=m.equipamiento,
            personal=m.personal,
        )


@shared_task
def alertar_comisiones_vencidas():
    """Alerta sobre comisiones vencidas o no iniciadas."""
    from .models import ComisionServicio
    from apps.alertas.models import Alerta
    hoy = timezone.now().date()

    # Vencidas
    for c in ComisionServicio.objects.filter(
        estado='EN_CURSO',
        fecha_fin_prevista__lt=hoy,
    ):
        Alerta.objects.create(
            tipo='COMISION_VENCIDA',
            nivel='ALTA',
            mensaje=f'Comisión {c.codigo} venció el {c.fecha_fin_prevista}.',
        )

    # No iniciadas
    for c in ComisionServicio.objects.filter(
        estado='PLANIFICADA',
        fecha_inicio__lt=hoy - timedelta(days=3),
    ):
        Alerta.objects.create(
            tipo='COMISION_NO_INICIADA',
            nivel='MEDIA',
            mensaje=f'Comisión {c.codigo} no fue iniciada en la fecha prevista.',
        )


@shared_task
def alertar_internamientos_prolongados():
    """Alerta sobre internamientos > 30 días."""
    from .models import InternamientoEquipo
    from apps.alertas.models import Alerta
    limite = timezone.now().date() - timedelta(days=30)
    for i in InternamientoEquipo.objects.filter(
        estado='INTERNADO',
        fecha_ingreso__lt=limite,
    ):
        Alerta.objects.create(
            tipo='INTERNAMIENTO_PROLONGADO',
            nivel='MEDIA',
            mensaje=f'Equipo {i.equipamiento} internado desde {i.fecha_ingreso}.',
            equipamiento=i.equipamiento,
        )
```

### 10.2 Programación

```python
# config/celery.py (agregar beat_schedule)

app.conf.beat_schedule = {
    # ... existentes ...
    'cerrar-servicios-vencidos': {
        'task': 'apps.operaciones.tasks.cerrar_servicios_vencidos',
        'schedule': 3600.0,  # cada hora
    },
    'alertar-no-retorno': {
        'task': 'apps.operaciones.tasks.alertar_no_retorno',
        'schedule': 7200.0,  # cada 2 horas
    },
    'alertar-comisiones-vencidas': {
        'task': 'apps.operaciones.tasks.alertar_comisiones_vencidas',
        'schedule': 86400.0,  # diario
    },
    'alertar-internamientos-prolongados': {
        'task': 'apps.operaciones.tasks.alertar_internamientos_prolongados',
        'schedule': 86400.0,
    },
}
```

---

## 11. Frontend (Vue 3)

### 11.1 Vistas nuevas

```
frontend/src/views/operaciones/
├── ServicioDiarioView.vue       → lista + apertura + cierre
├── ServicioDiarioDetalle.vue    → detalle en vivo
├── ComisionView.vue             → lista + CRUD
├── ComisionDetalle.vue          → detalle + seguimiento
├── InternamientoView.vue        → lista + registro
└── ImportarDocumento.vue        → upload + vista previa
```

### 11.2 Componentes nuevos

```
frontend/src/components/operaciones/
├── ServicioForm.vue             → cabecera + precarga de afectaciones
├── DetalleMovimientos.vue       → tabla de movimientos
├── RetornoForm.vue              → cierre individual/masivo
├── ComisionForm.vue             → cabecera + nómina + equipos
├── InternamientoForm.vue
├── UploadDocumento.vue          → drag&drop + preview
└── VistaPreviaParser.vue        → campos editables + filas en rojo
```

### 11.3 Rutas

```javascript
// frontend/src/router/index.js (agregar)

{
  path: '/operaciones/servicio-diario',
  name: 'servicio-diario',
  component: () => import('@/views/operaciones/ServicioDiarioView.vue'),
  meta: { requiresAuth: true }
},
{
  path: '/operaciones/servicio-diario/:id',
  name: 'servicio-diario-detalle',
  component: () => import('@/views/operaciones/ServicioDiarioDetalle.vue'),
  meta: { requiresAuth: true }
},
{
  path: '/operaciones/comisiones',
  name: 'comisiones',
  component: () => import('@/views/operaciones/ComisionView.vue'),
  meta: { requiresAuth: true }
},
{
  path: '/operaciones/comisiones/:id',
  name: 'comision-detalle',
  component: () => import('@/views/operaciones/ComisionDetalle.vue'),
  meta: { requiresAuth: true }
},
{
  path: '/operaciones/internamientos',
  name: 'internamientos',
  component: () => import('@/views/operaciones/InternamientoView.vue'),
  meta: { requiresAuth: true }
},
{
  path: '/operaciones/importar',
  name: 'importar-documento',
  component: () => import('@/views/operaciones/ImportarDocumento.vue'),
  meta: { requiresAuth: true }
},
```

---

## 12. Plan de fases

```
Fase 0 (saneamiento) ─► Fase 1 (auth real) ─► Fase 2 (reglas negocio)
                                                      │
                                                      ▼
                    ┌──── FASE 2.5 — OPERACIONES DIARIAS ────┐
                    │ 2.5.1 Modelos + migraciones + admin     │
                    │ 2.5.2 Servicio Diario                   │
                    │ 2.5.3 Comisiones                        │
                    │ 2.5.4 Internamiento + Novedades         │
                    │ 2.5.5 Reportería PDF/Excel + Dashboard  │
                    │ 2.5.6 Celery + alertas + auditoría      │
                    │ 2.5.7 Importación Excel/Word/PDF        │
                    │ 2.5.8 Pruebas E2E                       │
                    └─────────────────────────────────────────┘
                                                      │
                    Fase 3 (frontend) ─► Fase 4 ─► Fase 5 (producción)
```

**Duración estimada:** 4 semanas de desarrollo + 1 semana de pruebas piloto con grupo ALFA.

---

## 13. Estructura de archivos

### 13.1 Backend

```
apps/operaciones/
├── __init__.py
├── apps.py
├── admin.py
├── models.py                    ← 7 modelos
├── services.py                  ← lógica transaccional
├── serializers.py
├── views.py
├── urls.py
├── reportes.py                  ← PDF/Excel
├── tasks.py                     ← Celery
├── parsers/
│   ├── __init__.py
│   ├── base.py
│   ├── excel_parser.py
│   ├── word_parser.py
│   └── pdf_parser.py
├── templates/operaciones/
│   ├── servicio_diario_pdf.html
│   ├── comision_inicio_pdf.html
│   ├── comision_seguimiento_pdf.html
│   └── comision_cierre_pdf.html
├── management/commands/
│   ├── generar_plantillas.py    ← genera los .xlsx
│   └── importar_datos_demo.py
├── tests/
│   ├── test_servicios.py
│   ├── test_comisiones.py
│   ├── test_internamientos.py
│   └── test_parsers.py
└── migrations/
```

### 13.2 Frontend

```
frontend/src/
├── views/operaciones/
│   ├── ServicioDiarioView.vue
│   ├── ServicioDiarioDetalle.vue
│   ├── ComisionView.vue
│   ├── ComisionDetalle.vue
│   ├── InternamientoView.vue
│   └── ImportarDocumento.vue
├── components/operaciones/
│   ├── ServicioForm.vue
│   ├── DetalleMovimientos.vue
│   ├── RetornoForm.vue
│   ├── ComisionForm.vue
│   ├── InternamientoForm.vue
│   ├── UploadDocumento.vue
│   └── VistaPreviaParser.vue
├── stores/
│   ├── operaciones.js
│   └── comisiones.js
└── api/
    └── operaciones.js
```

---

## 14. Scripts generadores

### 14.1 Generador de plantillas Excel

```python
# apps/operaciones/management/commands/generar_plantillas.py

from django.core.management.base import BaseCommand
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter


TIPOS_EQUIPO = [
    'Pistola', 'Fusil', 'Carabina', 'Grillete', 'Mira',
    'Linterna', 'Casco Balístico', 'Placa Balística', 'Escudo Balístico',
]

DEPARTAMENTOS = [
    'AMAZONAS', 'ÁNCASH', 'APURÍMAC', 'AREQUIPA', 'AYACUCHO', 'CAJAMARCA',
    'CALLAO', 'CUSCO', 'HUANCAVELICA', 'HUÁNUCO', 'ICA', 'JUNÍN',
    'LA LIBERTAD', 'LAMBAYEQUE', 'LIMA', 'LORETO', 'MADRE DE DIOS',
    'MOQUEGUA', 'PASCO', 'PIURA', 'PUNO', 'SAN MARTÍN', 'TACNA',
    'TUMBES', 'UCAYALI',
]


def _estilo_encabezado(cell):
    cell.font = Font(bold=True, color='FFFFFF')
    cell.fill = PatternFill('solid', fgColor='2C3E50')
    cell.alignment = Alignment(horizontal='center', vertical='center')


def _estilo_titulo(cell):
    cell.font = Font(bold=True, size=14, color='FFFFFF')
    cell.fill = PatternFill('solid', fgColor='1A252F')
    cell.alignment = Alignment(horizontal='center', vertical='center')


class Command(BaseCommand):
    help = 'Genera las plantillas Excel de Servicio Diario y Comisión'

    def add_arguments(self, parser):
        parser.add_argument('--out', default='./plantillas', help='Directorio de salida')

    def handle(self, *args, **options):
        import os
        os.makedirs(options['out'], exist_ok=True)
        self._generar_servicio_diario(options['out'])
        self._generar_comision(options['out'])
        self.stdout.write(self.style.SUCCESS(
            f"Plantillas generadas en {options['out']}"
        ))

    def _generar_servicio_diario(self, out_dir):
        wb = Workbook()

        # Hoja CABECERA
        ws = wb.active
        ws.title = 'CABECERA'
        ws.merge_cells('A1:B1')
        ws['A1'] = 'SERVICIO DIARIO SIGARM'
        _estilo_titulo(ws['A1'])

        campos = [
            ('FECHA', '2026-09-20'),
            ('GRUPO', 'ALFA'),
            ('TURNO', 'DIA'),
            ('TIPO DE SERVICIO', 'PATRULLAJE'),
            ('ABIERTO POR (CIP)', '31444673'),
            ('AUTORIZADO POR (CIP)', '31444673'),
            ('OBSERVACIONES', ''),
        ]
        for i, (label, default) in enumerate(campos, start=3):
            ws.cell(row=i, column=1, value=label).font = Font(bold=True)
            ws.cell(row=i, column=2, value=default)

        # Validaciones
        dv_grupo = DataValidation(type='list', formula1='"ALFA,BRAVO"', allow_blank=False)
        ws.add_data_validation(dv_grupo)
        dv_grupo.add('B4')

        dv_turno = DataValidation(type='list', formula1='"DIA,NOCHE"', allow_blank=False)
        ws.add_data_validation(dv_turno)
        dv_turno.add('B5')

        dv_tipo = DataValidation(
            type='list',
            formula1='"PATRULLAJE,OPERATIVO,SEGURIDAD,OTROS"',
            allow_blank=False,
        )
        ws.add_data_validation(dv_tipo)
        dv_tipo.add('B6')

        # Hoja DETALLE
        ws2 = wb.create_sheet('DETALLE')
        headers = [
            'N°', 'CIP', 'GRADO', 'NOMBRES Y APELLIDOS', 'TIPO EQUIPO',
            'MARCA', 'MODELO', 'N° SERIE', 'ORIGEN', 'MOTIVO',
            'HORA SALIDA', 'HORA RETORNO', 'OBSERVACIONES',
        ]
        for col, h in enumerate(headers, start=1):
            c = ws2.cell(row=1, column=col, value=h)
            _estilo_encabezado(c)
            ws2.column_dimensions[get_column_letter(col)].width = 18

        # Validación TIPO EQUIPO
        dv_eq = DataValidation(
            type='list',
            formula1=f'"{",".join(TIPOS_EQUIPO)}"',
            allow_blank=False,
        )
        ws2.add_data_validation(dv_eq)
        dv_eq.add(f'E2:E500')

        # Validación ORIGEN
        dv_or = DataValidation(
            type='list',
            formula1='"AFECTADO,NO_AFECTADO,EXCEPCION"',
            allow_blank=False,
        )
        ws2.add_data_validation(dv_or)
        dv_or.add('I2:I500')

        # Hoja INSTRUCCIONES
        ws3 = wb.create_sheet('INSTRUCCIONES')
        ws3['A1'] = 'INSTRUCCIONES PARA LLENAR'
        _estilo_titulo(ws3['A1'])
        instrucciones = [
            '1. Complete primero la hoja CABECERA.',
            '2. En la hoja DETALLE, una fila por cada equipo que sale.',
            '3. REGLAS:',
            '   - El CIP debe existir en el sistema.',
            '   - El N° SERIE debe existir en el inventario.',
            '   - Si el equipo NO está afectado al policía, ORIGEN = NO_AFECTADO',
            '     y MOTIVO obligatorio.',
            '   - Un N° SERIE no puede repetirse.',
            '   - Un CIP no puede repetirse con el mismo tipo,',
            '     EXCEPTO Placa Balística (siempre 2 filas).',
            '4. Fechas: AAAA-MM-DD. Horas: HH:MM (24h).',
            '5. No modifique encabezados ni inserte filas vacías.',
        ]
        for i, txt in enumerate(instrucciones, start=3):
            ws3.cell(row=i, column=1, value=txt)

        wb.save(f'{out_dir}/PLANTILLA_SERVICIO_DIARIO.xlsx')

    def _generar_comision(self, out_dir):
        wb = Workbook()

        # Hoja CABECERA
        ws = wb.active
        ws.title = 'CABECERA'
        ws.merge_cells('A1:B1')
        ws['A1'] = 'COMISIÓN DE SERVICIO SIGARM'
        _estilo_titulo(ws['A1'])

        campos = [
            ('CÓDIGO', 'COM-2026-001'),
            ('DESTINO', ''),
            ('DEPARTAMENTO', 'LIMA'),
            ('PROVINCIA', ''),
            ('FECHA INICIO', '2026-10-01'),
            ('FECHA FIN PREVISTA', ''),
            ('MOTIVO', ''),
            ('RESPONSABLE (CIP)', ''),
            ('AUTORIZADO POR (CIP)', '31444673'),
            ('DOCUMENTO AUTORIZACIÓN', ''),
            ('OBSERVACIONES', ''),
        ]
        for i, (label, default) in enumerate(campos, start=3):
            ws.cell(row=i, column=1, value=label).font = Font(bold=True)
            ws.cell(row=i, column=2, value=default)

        dv_dep = DataValidation(
            type='list',
            formula1=f'"{",".join(DEPARTAMENTOS)}"',
            allow_blank=False,
        )
        ws.add_data_validation(dv_dep)
        dv_dep.add('B5')

        # Hoja NOMINA
        ws2 = wb.create_sheet('NOMINA')
        headers_nom = ['N°', 'CIP', 'GRADO', 'NOMBRES Y APELLIDOS', 'ROL', 'OBSERVACIONES']
        for col, h in enumerate(headers_nom, start=1):
            c = ws2.cell(row=1, column=col, value=h)
            _estilo_encabezado(c)
            ws2.column_dimensions[get_column_letter(col)].width = 20

        dv_rol = DataValidation(type='list', formula1='"OPERADOR"', allow_blank=False)
        ws2.add_data_validation(dv_rol)
        dv_rol.add('E2:E200')

        # Hoja EQUIPOS
        ws3 = wb.create_sheet('EQUIPOS')
        headers_eq = [
            'N°', 'CIP PORTADOR', 'TIPO EQUIPO', 'MARCA', 'MODELO',
            'N° SERIE', 'ORIGEN', 'MOTIVO', 'FECHA SALIDA',
            'FECHA RETORNO PREVISTA', 'OBSERVACIONES',
        ]
        for col, h in enumerate(headers_eq, start=1):
            c = ws3.cell(row=1, column=col, value=h)
            _estilo_encabezado(c)
            ws3.column_dimensions[get_column_letter(col)].width = 18

        dv_eq = DataValidation(
            type='list',
            formula1=f'"{",".join(TIPOS_EQUIPO)}"',
            allow_blank=False,
        )
        ws3.add_data_validation(dv_eq)
        dv_eq.add('C2:C500')

        dv_or = DataValidation(
            type='list',
            formula1='"AFECTADO,NO_AFECTADO,EXCEPCION"',
            allow_blank=False,
        )
        ws3.add_data_validation(dv_or)
        dv_or.add('G2:G500')

        # Hoja INSTRUCCIONES
        ws4 = wb.create_sheet('INSTRUCCIONES')
        ws4['A1'] = 'INSTRUCCIONES PARA LLENAR'
        _estilo_titulo(ws4['A1'])
        instrucciones = [
            '1. Complete primero la hoja CABECERA.',
            '2. NOMINA: todo el personal que participa (ROL = OPERADOR).',
            '3. EQUIPOS: una fila por cada equipo.',
            '   - CIP PORTADOR debe estar en NOMINA.',
            '   - Si no está afectado al portador, ORIGEN = NO_AFECTADO',
            '     y MOTIVO obligatorio.',
            '4. FECHA FIN puede quedar vacía si es indefinida.',
            '5. Fechas: AAAA-MM-DD.',
            '6. No modifique encabezados ni inserte filas vacías.',
        ]
        for i, txt in enumerate(instrucciones, start=3):
            ws4.cell(row=i, column=1, value=txt)

        wb.save(f'{out_dir}/PLANTILLA_COMISION.xlsx')
```

**Uso:**
```bash
python manage.py generar_plantillas --out ./plantillas
```

### 14.2 Instalación de dependencias

```bash
# Backend
pip install openpyxl pdfplumber python-docx

# Opcional (OCR, Fase 3)
pip install pytesseract pdf2image pdfsmartocr
# Además: instalar Tesseract-OCR en el sistema operativo
```

---

## 15. Checklist de implementación

### Fase 2.5.1 — Modelos
- [ ] Crear app `operaciones`
- [ ] Definir 7 modelos en `models.py`
- [ ] Añadir `INTERNADO` a `Equipamiento.estado`
- [ ] Añadir tipos nuevos a `Alerta.TIPO_CHOICES`
- [ ] Generar y aplicar migraciones
- [ ] Registrar modelos en admin
- [ ] Cargar datos iniciales: Grupos ALFA/BRAVO, Tipos de Servicio

### Fase 2.5.2 — Servicio Diario
- [ ] Implementar `services.py`: `abrir_servicio_diario`, `cerrar_servicio_diario`
- [ ] Validaciones: CIP, serie, duplicados, límite por tipo
- [ ] ViewSet `ServicioDiarioViewSet`
- [ ] Endpoint cerrar con estados de retorno
- [ ] Endpoint agregar equipo (refuerzo)
- [ ] Tests unitarios de services

### Fase 2.5.3 — Comisiones
- [ ] `iniciar_comision`, `finalizar_comision` en services
- [ ] ViewSet `ComisionViewSet`
- [ ] Endpoints: iniciar, finalizar, cancelar, agregar-equipo, relevar-personal
- [ ] Tests de ciclo completo

### Fase 2.5.4 — Internamiento
- [ ] `internar_equipo`, `reingresar_equipo` en services
- [ ] ViewSet `InternamientoViewSet`
- [ ] Endpoint reingresar
- [ ] Bloqueo de equipos internados en disponibilidad

### Fase 2.5.5 — Reportería
- [ ] `generar_pdf_servicio_diario`
- [ ] `generar_pdf_comision_inicio`, `_seguimiento`, `_cierre`
- [ ] Exportación Excel (servicio y comisión)
- [ ] Endpoint historial por equipo (timeline)
- [ ] Endpoint reporte pendientes

### Fase 2.5.6 — Celery + Alertas
- [ ] 4 tareas en `tasks.py`
- [ ] Registro en `beat_schedule`
- [ ] Eventos de seguridad automáticos en no-retorno
- [ ] Marcar operaciones críticas en auditoría

### Fase 2.5.7 — Importación
- [ ] `BaseParser` + 3 parsers (Excel, Word, PDF)
- [ ] Comando `generar_plantillas`
- [ ] Endpoints `importar/servicio/` e `importar/comision/`
- [ ] Endpoints `plantillas/servicio/` y `plantillas/comision/`
- [ ] Frontend: `UploadDocumento.vue` + `VistaPreviaParser.vue`
- [ ] Tests de parsers con archivos de ejemplo

### Fase 2.5.8 — Pruebas E2E
- [ ] Flujo servicio diario: abrir → salir → retornar → cerrar → PDF
- [ ] Flujo comisión: planificar → iniciar → seguimiento → cerrar → PDF
- [ ] Flujo internamiento: salida → novedad → internamiento → reingreso
- [ ] Flujo importación: subir Excel → corregir → confirmar
- [ ] Piloto con grupo ALFA real

### Infraestructura
- [ ] Actualizar `requirements.txt`
- [ ] Configurar `LOGGING` para `logs/sigarm.log`
- [ ] Configurar Celery beat con las 4 tareas nuevas
- [ ] Documentar endpoints en README

---

## Anexo A — Prompts sugeridos para OpenCode

### A.1 Setup inicial

```
Estoy en D:\Proyectos\GRECCOCLAUDE. Quiero implementar el módulo
de operaciones (Servicio Diario, Comisiones, Internamiento, Importación)
según el documento SIGARM_UPGRADE_OPERACIONES.md.

Paso 1: crea la app 'operaciones' en apps/ y copia los 7 modelos
del documento en apps/operaciones/models.py.
```

### A.2 Servicios

```
Implementa apps/operaciones/services.py con las funciones:
- abrir_servicio_diario
- cerrar_servicio_diario
- iniciar_comision
- finalizar_comision
- internar_equipo
- reingresar_equipo

Usa las reglas del documento (sección 4).
```

### A.3 Parser

```
Implementa apps/operaciones/parsers/excel_parser.py
siguiendo la estructura del documento (sección 8.2).
Incluye validaciones de CIP, serie, duplicados y límite por tipo.
```

### A.4 Generador de plantillas

```
Implementa apps/operaciones/management/commands/generar_plantillas.py
según la sección 14.1 del documento. Debe generar:
- PLANTILLA_SERVICIO_DIARIO.xlsx
- PLANTILLA_COMISION.xlsx
```

### A.5 Frontend

```
Crea frontend/src/views/operaciones/ServicioDiarioView.vue
con: lista de servicios, botón "Abrir Servicio", modal con
precarga de afectaciones del grupo, y tabla de movimientos.
```

---

## Anexo B — Orden de ejecución recomendado

```
DÍA 1-2:   Modelos + migraciones + admin
DÍA 3-4:   Services + tests unitarios
DÍA 5-6:   Servicio Diario (API + PDF)
DÍA 7-9:   Comisiones (API + 3 PDFs)
DÍA 10:    Internamiento
DÍA 11:    Celery + alertas
DÍA 12-14: Parser Excel + generador de plantillas
DÍA 15-16: Frontend Servicio Diario
DÍA 17-18: Frontend Comisiones
DÍA 19:    Frontend Internamiento + Importación
DÍA 20:    Pruebas E2E + piloto grupo ALFA
```

---

**FIN DEL DOCUMENTO**

Este documento contiene **todo lo requerido desde el inicio**: contexto, decisiones, modelos, reglas, API, flujos, plantillas Excel, parser, reportería, Celery, frontend, fases, scripts y checklist. Está listo para copiarse a un archivo `.md` en `D:\Proyectos\GRECCOCLAUDE\` y trabajarlo directamente con OpenCode.