"""Filtros de listado para `Afectacion` (django-filter)."""

from __future__ import annotations

from django.db.models import QuerySet
from django_filters import rest_framework as filters

from apps.afectaciones.models import Afectacion


class AfectacionFilter(filters.FilterSet):
    """Filtros del listado de afectaciones.

    El campo `estado` acepta únicamente los valores definidos en
    `Afectacion.EstadoAfectacion` (ACTIVA, DEVUELTA, EXTRAVIADA), pero
    también los valores globales "vacíos" que envía el frontend cuando el
    usuario elige "Estado: todos" (``""``, ``"todos"``, ``"all"``): en ese
    caso NO se aplica ningún filtro de estado (``Afectacion.objects.all()``).

    Esto evita el error de validación de django-filter
    ("Escoja una opción válida. Esa opción no está entre las disponibles."),
    que ocurre porque el ChoiceFilter autogenerado rechaza cualquier valor
    que no esté en la lista de `choices` del modelo.
    """

    estado = filters.CharFilter(method="filtrar_estado")

    class Meta:
        model = Afectacion
        fields = ["estado", "personal", "equipamiento"]

    def filtrar_estado(
        self, queryset: QuerySet[Afectacion], name: str, value: str
    ) -> QuerySet[Afectacion]:
        valor = (value or "").strip().lower()
        if valor in {"", "todos", "todas", "all", "ninguno", "none", "cualquiera"}:
            return queryset
        # Coincidencia insensible a mayúsculas: evita que "activa" (minúscula)
        # devuelva una lista vacía cuando la BD guarda "ACTIVA".
        return queryset.filter(estado__iexact=valor)
