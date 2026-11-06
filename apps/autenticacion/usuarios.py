"""
Gestión de usuarios técnicos y sus roles (solo administradores).

Expone el CRUD de `auth.User` + `PerfilUsuario`, la asignación de rol
(ADMIN / ARMERO) y el reseteo de contraseña. La API se monta en
`/api/usuarios/` y está protegida con `EsAdministrador`.
"""

from __future__ import annotations

from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.autenticacion.models import PerfilUsuario
from apps.core.permissions import EsAdministrador


# ----------------------------------------------------------------------
# Serializers
# ----------------------------------------------------------------------
class UsuarioOutputSerializer(serializers.ModelSerializer):
    """Representación de un usuario con su rol y datos de perfil."""

    nombre = serializers.SerializerMethodField()
    rol = serializers.SerializerMethodField()
    telefono = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "nombre",
            "first_name",
            "last_name",
            "email",
            "rol",
            "telefono",
            "is_active",
            "is_staff",
            "is_superuser",
            "last_login",
            "date_joined",
        ]
        read_only_fields = fields

    def get_nombre(self, obj: User) -> str:
        return obj.get_full_name() or obj.username

    def get_rol(self, obj: User) -> str:
        if obj.is_superuser:
            return "ADMIN"
        perfil = getattr(obj, "perfil", None)
        if perfil is not None:
            return perfil.rol
        return "ARMERO" if obj.is_staff else "—"

    def get_telefono(self, obj: User) -> str:
        perfil = getattr(obj, "perfil", None)
        return perfil.telefono if perfil is not None else ""


class UsuarioCreateInputSerializer(serializers.Serializer):
    """Alta de un usuario técnico (armero/encargado o administrador)."""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=8, max_length=128, write_only=True)
    first_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    last_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    email = serializers.EmailField(
        required=False, allow_blank=True, default=""
    )
    rol = serializers.ChoiceField(
        choices=PerfilUsuario.Rol.choices,
        default=PerfilUsuario.Rol.ARMERO,
    )
    telefono = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )
    is_active = serializers.BooleanField(default=True)


class UsuarioUpdateInputSerializer(serializers.Serializer):
    """Edición parcial de un usuario (sin cambiar su contraseña)."""

    first_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    last_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    email = serializers.EmailField(required=False, allow_blank=True)
    rol = serializers.ChoiceField(
        choices=PerfilUsuario.Rol.choices, required=False
    )
    telefono = serializers.CharField(
        max_length=20, required=False, allow_blank=True
    )
    is_active = serializers.BooleanField(required=False)


class ResetPasswordInputSerializer(serializers.Serializer):
    """Nueva contraseña para un usuario existente."""

    password = serializers.CharField(min_length=8, max_length=128, write_only=True)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _sincronizar_perfil(user: User, rol: str, telefono: str) -> None:
    PerfilUsuario.objects.update_or_create(
        user=user,
        defaults={"rol": rol, "telefono": telefono or ""},
    )


def _es_ultimo_administrador(user: User) -> bool:
    """True si `user` es el único administrador activo del sistema."""
    if not (user.is_superuser or getattr(getattr(user, "perfil", None), "rol", "") == "ADMIN"):
        return False
    return not User.objects.filter(is_superuser=True).exclude(pk=user.pk).exists()


# ----------------------------------------------------------------------
# ViewSet
# ----------------------------------------------------------------------
class UsuarioViewSet(viewsets.ModelViewSet):
    """
    CRUD de usuarios técnicos de SIGARM.

    - `GET    /api/usuarios/`              → listar
    - `POST   /api/usuarios/`              → crear
    - `GET    /api/usuarios/{id}/`         → detalle
    - `PATCH  /api/usuarios/{id}/`         → editar
    - `DELETE /api/usuarios/{id}/`         → eliminar (no superusuarios)
    - `POST   /api/usuarios/{id}/reset-password/`
    """

    queryset = User.objects.select_related("perfil").order_by("username")
    serializer_class = UsuarioOutputSerializer
    permission_classes = [EsAdministrador]
    pagination_class = None
    search_fields = ["username", "first_name", "last_name", "email"]
    ordering_fields = ["username", "date_joined", "last_login"]

    def create(self, request):
        entrada = UsuarioCreateInputSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        username = datos["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {"username": ["Ya existe un usuario con ese nombre."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                password=datos["password"],
                first_name=datos.get("first_name", ""),
                last_name=datos.get("last_name", ""),
                email=datos.get("email", ""),
                is_active=datos.get("is_active", True),
                is_staff=datos["rol"] == PerfilUsuario.Rol.ADMIN,
            )
            _sincronizar_perfil(user, datos["rol"], datos.get("telefono", ""))

        return Response(
            UsuarioOutputSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(self, request, *args, **kwargs):
        user = self.get_object()
        entrada = UsuarioUpdateInputSerializer(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        if user.pk == request.user.pk:
            if datos.get("is_active") is False:
                return Response(
                    {"is_active": ["No puede desactivar su propia cuenta."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if datos.get("rol") and datos["rol"] != "ADMIN":
                return Response(
                    {"rol": ["No puede quitarse a sí mismo el rol de administrador."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if datos.get("is_active") is False and _es_ultimo_administrador(user):
            return Response(
                {"is_active": ["No puede desactivar al último administrador activo."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for campo in ("first_name", "last_name", "email", "is_active"):
                if campo in datos:
                    setattr(user, campo, datos[campo])

            if "rol" in datos:
                # Un superusuario siempre conserva acceso de administrador.
                if not user.is_superuser:
                    user.is_staff = datos["rol"] == PerfilUsuario.Rol.ADMIN

            user.save()

            perfil = getattr(user, "perfil", None)
            if "rol" in datos or "telefono" in datos:
                rol = datos.get("rol", perfil.rol if perfil else PerfilUsuario.Rol.ARMERO)
                telefono = datos.get(
                    "telefono", perfil.telefono if perfil else ""
                )
                _sincronizar_perfil(user, rol, telefono)

        # Refresca la relación `perfil` cacheada por `select_related` para que
        # la respuesta refleje el rol recién guardado.
        user = User.objects.select_related("perfil").get(pk=user.pk)
        return Response(UsuarioOutputSerializer(user).data)

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        if user.is_superuser:
            return Response(
                {"error": ["No se puede eliminar a un superusuario."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if user.pk == request.user.pk:
            return Response(
                {"error": ["No puede eliminar su propia cuenta."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        entrada = ResetPasswordInputSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        user.set_password(entrada.validated_data["password"])
        user.save(update_fields=["password"])
        return Response({"ok": True, "username": user.username})

    @action(detail=False, methods=["get"], url_path="roles")
    def roles(self, request):
        return Response(
            [
                {"value": valor, "label": etiqueta}
                for valor, etiqueta in PerfilUsuario.Rol.choices
            ]
        )
