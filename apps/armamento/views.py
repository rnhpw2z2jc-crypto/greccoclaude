from rest_framework import viewsets
from apps.armamento.models import Equipamiento, TipoEquipamiento
# Si usas serializers (que veo en tu captura que tienes serializer.py)
# Nota: Si tu archivo se llama serializer.py en singular, lo importamos así:
from apps.armamento.serializer import EquipamientoSerializer, TipoEquipamientoSerializer 

class TipoEquipamientoViewSet(viewsets.ModelViewSet):
    queryset = TipoEquipamiento.objects.all()
    serializer_class = TipoEquipamientoSerializer

class EquipamientoViewSet(viewsets.ModelViewSet):
    queryset = Equipamiento.objects.all()
    serializer_class = EquipamientoSerializer