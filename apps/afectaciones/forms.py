"""
Formularios personalizados de la aplicación `afectaciones`.

`AfectacionAdminForm` agrega un campo NO-modelo (`tipo_equipamiento`) que
sirve como filtro previo para acotar el desplegable de `equipamiento`,
evitando que el operador tenga que buscar entre cientos de fusiles
serializados mezclados con cascos, miras, placas y linternas.
"""

from __future__ import annotations

from django import forms

from apps.afectaciones.models import Afectacion
from apps.armamento.models import Equipamiento, TipoEquipamiento


class AfectacionAdminForm(forms.ModelForm):
    """
    Formulario de `Afectacion` para el Django Admin, con selección
    dependiente: primero Tipo de Equipo, luego Número de Serie/Modelo
    filtrado dinámicamente por ese tipo (vía AJAX, ver admin.py).
    """

    tipo_equipamiento = forms.ModelChoiceField(
        queryset=TipoEquipamiento.objects.all().order_by("nombre"),
        required=False,
        label="1. Tipo de Equipo",
        help_text="Seleccione primero el tipo para filtrar el equipamiento disponible.",
    )

    class Meta:
        model = Afectacion
        fields = [
            "personal",
            "tipo_equipamiento",
            "equipamiento",
            "autorizado_por",
            "cantidad",
            "observaciones",
        ]
        labels = {
            "equipamiento": "2. Equipo Específico (N° de Serie / Lote)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Al EDITAR una afectación existente: precargamos el tipo y dejamos
        # el equipamiento actual visible en el desplegable (aunque esté
        # ASIGNADO, porque es justamente el que ya tiene esta afectación).
        if self.instance and self.instance.pk and self.instance.equipamiento_id:
            equipo_actual = self.instance.equipamiento
            self.fields["tipo_equipamiento"].initial = equipo_actual.tipo_id
            self.fields["equipamiento"].queryset = Equipamiento.objects.filter(
                pk=equipo_actual.pk
            )
        else:
            # Al CREAR: el select de equipamiento empieza vacío; se llena
            # dinámicamente por JS al elegir el tipo (ver admin_afectacion_dinamico.js).
            self.fields["equipamiento"].queryset = Equipamiento.objects.none()

        self.fields["equipamiento"].widget.attrs.update(
            {"class": "equipamiento-select", "style": "min-width: 420px;"}
        )
        self.fields["tipo_equipamiento"].widget.attrs.update(
            {"class": "tipo-equipamiento-select", "style": "min-width: 320px;"}
        )

    def clean(self):
        """Valida que el equipamiento elegido pertenezca al tipo seleccionado."""
        cleaned_data = super().clean()
        tipo = cleaned_data.get("tipo_equipamiento")
        equipamiento = cleaned_data.get("equipamiento")

        if tipo and equipamiento and equipamiento.tipo_id != tipo.id:
            raise forms.ValidationError(
                "El equipamiento seleccionado no corresponde al Tipo de Equipo elegido. "
                "Vuelva a seleccionar el número de serie tras cambiar el tipo."
            )
        if not equipamiento:
            raise forms.ValidationError(
                "Debe seleccionar un equipo específico (número de serie o lote)."
            )
        return cleaned_data