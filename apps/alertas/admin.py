from django.contrib import admin
from apps.alertas.models import Alerta

@admin.register(Alerta)
class AlertaAdmin(admin.ModelAdmin):
    list_display = ("fecha_creacion", "tipo", "nivel", "mensaje", "personal", "resuelta")
    list_filter = ("tipo", "nivel", "resuelta")
    ordering = ("-fecha_creacion",)
    search_fields = ("mensaje", "personal__cip")