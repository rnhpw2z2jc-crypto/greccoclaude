"""Crea el perfil de acceso inicial para los usuarios técnicos ya existentes."""

from __future__ import annotations

from django.conf import settings
from django.db import migrations


def crear_perfiles(apps, schema_editor):
    User = apps.get_model("auth", "User")
    PerfilUsuario = apps.get_model("autenticacion", "PerfilUsuario")

    for user in User.objects.all():
        rol = "ADMIN" if user.is_superuser else ("ARMERO" if user.is_staff else "CONSULTA")
        PerfilUsuario.objects.get_or_create(
            user=user,
            defaults={"rol": rol},
        )


def borrar_perfiles(apps, schema_editor):
    PerfilUsuario = apps.get_model("autenticacion", "PerfilUsuario")
    PerfilUsuario.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("autenticacion", "0003_perfilusuario"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(crear_perfiles, borrar_perfiles),
    ]
