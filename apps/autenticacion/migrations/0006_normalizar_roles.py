"""Normaliza perfiles: elimina el rol de solo consulta."""

from __future__ import annotations

from django.db import migrations


def consulta_a_armero(apps, schema_editor):
    PerfilUsuario = apps.get_model("autenticacion", "PerfilUsuario")
    PerfilUsuario.objects.filter(rol="CONSULTA").update(rol="ARMERO")


class Migration(migrations.Migration):

    dependencies = [
        ("autenticacion", "0005_alter_perfilusuario_rol"),
    ]

    operations = [
        migrations.RunPython(consulta_a_armero, migrations.RunPython.noop),
    ]
