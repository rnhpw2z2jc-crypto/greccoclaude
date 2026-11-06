from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.personal.models import Categoria, Grado, Personal
from apps.armamento.models import TipoEquipamiento, Equipamiento
from apps.afectaciones.models import Afectacion


class Command(BaseCommand):
    """Crea los datos de los casos de prueba de reportes de dotación.

    Idempotente: si un registro ya existe, lo omite.
    """

    help = "Crea personal, equipos y afectaciones de los casos de prueba de reportes."

    PASSWORD = "080211"

    def _personal(self, cip, dni, nombres, apellidos, grado, creados):
        p, created = Personal.objects.get_or_create(
            cip=cip,
            defaults={
                "dni": dni,
                "nombres": nombres,
                "apellidos": apellidos,
                "grado": grado,
                "categoria": grado.categoria,
                "estado": Personal.EstadoOperativo.ACTIVO,
                "password": make_password(self.PASSWORD),
            },
        )
        if created:
            creados.append(f"PERSONAL {p.cip} {p.grado} {p.apellidos}, {p.nombres}")
        return p

    def _equipo(self, tipo, modelo, numero_serie, creados):
        e, created = Equipamiento.objects.get_or_create(
            numero_serie=numero_serie,
            defaults={
                "tipo": tipo,
                "modelo": modelo,
                "estado": Equipamiento.EstadoEquipamiento.DISPONIBLE,
                "stock_disponible": 1,
            },
        )
        if created:
            creados.append(f"EQUIPO {e.modelo} ({tipo.nombre}) N/S {e.numero_serie}")
        return e

    def _afectacion(self, personal, equipo, cantidad, autorizado_por, creados):
        a, created = Afectacion.objects.get_or_create(
            personal=personal,
            equipamiento=equipo,
            defaults={
                "autorizado_por": autorizado_por,
                "cantidad": cantidad,
                "estado": Afectacion.EstadoAfectacion.ACTIVA,
                "fecha_afectacion": timezone.now(),
                "observaciones": "Caso de prueba (seed_casos_prueba)",
            },
        )
        if created:
            creados.append(
                f"AFECTACION {a.equipamiento.modelo} -> {a.personal.apellidos}"
            )
        return a

    def handle(self, *args, **options):
        creados = []

        # 1) Grados / categorías que faltan en el catálogo
        cat_oficial = Categoria.objects.get(nombre="OFICIAL")
        cat_oficial_superior, cat_c = Categoria.objects.get_or_create(
            nombre="OFICIAL SUPERIOR"
        )
        if cat_c:
            creados.append("CATEGORIA OFICIAL SUPERIOR")

        cap, cap_c = Grado.objects.get_or_create(nombre="CAP", categoria=cat_oficial)
        if cap_c:
            creados.append("GRADO CAP (OFICIAL)")
        cmdt, cmdt_c = Grado.objects.get_or_create(
            nombre="CMDTE", categoria=cat_oficial_superior
        )
        if cmdt_c:
            creados.append("GRADO CMDTE (OFICIAL SUPERIOR)")

        # 2) Personal de prueba
        admin = self._personal(
            "31089241", "41258963", "CARLOS", "RAMIREZ VALDEZ",
            Grado.objects.get(nombre="ST1", categoria__nombre="SUB OFICIAL"), creados,
        )
        p_cordova = self._personal(
            "31895420", "42893710", "LUIS ENRIQUE", "CORDOVA VALDIVIA", cap, creados,
        )
        p_mendoza = self._personal(
            "30521478", "40123478", "JORGE ANTONIO", "MENDOZA VILCHEZ", cmdt, creados,
        )

        # 3) Equipamiento de prueba
        tipo_pistola = TipoEquipamiento.objects.get(nombre="Pistola")
        tipo_placa = TipoEquipamiento.objects.get(nombre="Placa Balistica")
        tipo_carabina = TipoEquipamiento.objects.get(nombre="Carabina")
        tipo_mira = TipoEquipamiento.objects.get(nombre="Mira")
        tipo_grillete = TipoEquipamiento.objects.get(nombre="Grillete")

        p320 = self._equipo(tipo_pistola, "SIG SAUER P320", "SGP320-0001", creados)
        placa = self._equipo(tipo_placa, "ENGARDE DUAL", "ED-0001", creados)
        bush = self._equipo(tipo_carabina, "BUSHMASTER C15", "BC15-0001", creados)
        acog = self._equipo(tipo_mira, "TRIJICON ACOG 4X32", "TA01-0001", creados)
        grillete = self._equipo(tipo_grillete, "SMITH & WESSON M100", "SWM100-0001", creados)

        # 4) Afectaciones (CASO 2: CORDOVA; CASO 3: MENDOZA)
        self._afectacion(p_cordova, p320, 1, admin, creados)
        self._afectacion(p_cordova, placa, 1, admin, creados)
        self._afectacion(p_mendoza, bush, 1, admin, creados)
        self._afectacion(p_mendoza, acog, 1, admin, creados)
        self._afectacion(p_mendoza, grillete, 1, admin, creados)

        if creados:
            self.stdout.write(self.style.SUCCESS("Creados:"))
            for item in creados:
                self.stdout.write(f"  - {item}")
        else:
            self.stdout.write(self.style.WARNING(
                "Nada que crear: los datos de los casos de prueba ya existen."
            ))
