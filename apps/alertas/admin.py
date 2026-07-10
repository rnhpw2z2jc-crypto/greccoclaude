from django.contrib import admin
from apps.alertas.models import Alerta

@admin.register(Alerta)
class AlertaAdmin(admin.ModelAdmin):
    list_display = ('mensaje', 'creado_en')
    ordering = ('-creado_en',)
    search_fields = ('mensaje',)