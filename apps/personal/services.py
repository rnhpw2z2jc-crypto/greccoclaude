"""
Capa de servicios para la aplicación `personal`.

Toda la lógica de negocio referente al registro y validación operativa
del efectivo policial reside aquí. Modelos y (futuras) vistas permanecen
libres de reglas de negocio.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.personal.models import Categoria, Grado, Personal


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
    def obtener_personal_activo() -> list[Personal]:
        """
        Retorna el listado de personal actualmente en estado ACTIVO.

        Returns:
            Lista de instancias `Personal` con estado ACTIVO.
        """
        return list(
            Personal.objects.filter(estado=Personal.EstadoOperativo.ACTIVO)
        )
