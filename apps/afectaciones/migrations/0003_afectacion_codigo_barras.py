"""
Migration 0003 de `afectaciones`: agrega el código de barras único.

Se divide en tres pasos para que SQLite pueda aplicar el UNIQUE sobre una
columna poblada: (1) se agrega la columna sin restricción, (2) se asignan
códigos únicos a los registros existentes, (3) se activa el UNIQUE.
"""

from __future__ import annotations

from django.db import migrations, models
from django.utils import timezone


def backfill_codigo_barras(apps, schema_editor):
    """Asigna un código de barras único a cada afectación existente."""
    Afectacion = apps.get_model("afectaciones", "Afectacion")
    for afec in Afectacion.objects.all().order_by("pk"):
        fecha = afec.fecha_afectacion or timezone.now()
        Afectacion.objects.filter(pk=afec.pk).update(
            codigo_barras=f"SIGARM-{fecha:%Y%m%d}-{afec.pk:06d}"
        )


class Migration(migrations.Migration):

    dependencies = [
        ("afectaciones", "0002_afectacion_uq_afectacion_activa_unica_por_equipamiento"),
    ]

    operations = [
        migrations.AddField(
            model_name="afectacion",
            name="codigo_barras",
            field=models.CharField(
                max_length=40,
                blank=True,
                editable=False,
                help_text=(
                    "Código de barras único de la afectación (Code128), con formato "
                    "SIGARM-YYYYMMDD-NNNNNN. Se genera automáticamente al crear el registro."
                ),
            ),
        ),
        migrations.RunPython(backfill_codigo_barras, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="afectacion",
            name="codigo_barras",
            field=models.CharField(
                max_length=40,
                unique=True,
                blank=True,
                editable=False,
                help_text=(
                    "Código de barras único de la afectación (Code128), con formato "
                    "SIGARM-YYYYMMDD-NNNNNN. Se genera automáticamente al crear el registro."
                ),
            ),
        ),
    ]
