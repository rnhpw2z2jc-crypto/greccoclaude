"""Tests unitarios del módulo de OPERACIONES (SIGARM).

Cubren las reglas de negocio de los services:
- Apertura y cierre de Servicio Diario.
- Validaciones compartidas de movimientos (serie duplicada, personal ocupado,
  límite por tipo, equipo en servicio, equipo internado, motivo de excepción).
- Internamiento y reingreso (bloqueo/liberación de estado).
"""

from __future__ import annotations

from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.afectaciones.models import Afectacion
from apps.alertas.models import Alerta
from apps.armamento.models import Equipamiento, TipoEquipamiento
from apps.auditoria.models import EventoSeguridad
from apps.operaciones.models import (
    GrupoOperativo,
    InternamientoEquipo,
    MovimientoEquipo,
    ServicioDiario,
    TipoServicio,
)
from apps.operaciones.services import (
    AbrirServicioDTO,
    InternamientoDTO,
    MovimientoInputDTO,
    RetornoEquipoDTO,
    ServicioDiarioService,
    InternamientoService,
)
from apps.personal.models import Categoria, Grado, Personal


class OperacionesTestCase(TestCase):
    """Fixtures base reutilizables en todos los tests del módulo."""

    def setUp(self) -> None:
        self.categoria = Categoria.objects.create(nombre="Sub Oficial")
        self.grado = Grado.objects.create(
            categoria=self.categoria, nombre="ST3 PNP", orden_jerarquico=1
        )

        self.jefe = Personal.objects.create(
            cip="30890285", dni="10000001", nombres="JUAN JACINTO",
            apellidos="MESCUA AUCCATOMA", categoria=self.categoria,
            grado=self.grado, grupo_servicio="ALFA",
        )
        self.abridor = Personal.objects.create(
            cip="31444673", dni="10000002", nombres="MAXIMO",
            apellidos="GUTIERREZ TRUJILLO", categoria=self.categoria,
            grado=self.grado, grupo_servicio="ALFA",
        )
        self.portador = Personal.objects.create(
            cip="31478548", dni="10000003", nombres="MAO ERATOSTENES",
            apellidos="BALBOA ALEJANDRO", categoria=self.categoria,
            grado=self.grado, grupo_servicio="ALFA",
        )
        self.portador2 = Personal.objects.create(
            cip="31457730", dni="10000004", nombres="YURI ALEX",
            apellidos="LEIVA CANTO", categoria=self.categoria,
            grado=self.grado, grupo_servicio="BRAVO",
        )

        GrupoOperativo.objects.get_or_create(nombre="ALFA")
        GrupoOperativo.objects.get_or_create(nombre="BRAVO")
        self.tipo_fusil = TipoEquipamiento.objects.create(nombre="Fusil")
        self.tipo_placa = TipoEquipamiento.objects.create(nombre="Placa Balistica")

        self.fusil = Equipamiento.objects.create(
            tipo=self.tipo_fusil, modelo="ARAD 5", marca="IWI", numero_serie="F001",
        )
        self.fusil2 = Equipamiento.objects.create(
            tipo=self.tipo_fusil, modelo="ARAD 5", marca="IWI", numero_serie="F002",
        )
        self.placa1 = Equipamiento.objects.create(
            tipo=self.tipo_placa, modelo="NIVEL IV", numero_serie="P001",
        )
        self.placa2 = Equipamiento.objects.create(
            tipo=self.tipo_placa, modelo="NIVEL IV", numero_serie="P002",
        )

        self.tipo_servicio = TipoServicio.objects.get_or_create(
            nombre="PATRULLAJE", defaults={"descripcion": "Patrullaje preventivo"}
        )[0]

    def _mov(self, personal, equip: Equipamiento, origen="AFECTADO", motivo="") -> MovimientoInputDTO:
        return MovimientoInputDTO(
            personal_id=personal.id,
            equipamiento_id=equip.id,
            origen=origen,
            motivo_excepcion=motivo,
        )

    def _ptos(self, *movs: MovimientoInputDTO) -> tuple[MovimientoInputDTO, ...]:
        return tuple(movs)


class ServicioDiarioTests(OperacionesTestCase):
    def test_abrir_servicio_crea_movimientos(self):
        dto = AbrirServicioDTO(
            fecha=None,
            grupo="ALFA",
            turno=ServicioDiario.Turno.DIA,
            tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id,
            autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.fusil),
                self._mov(self.portador2, self.fusil2),
            ),
        )
        servicio = ServicioDiarioService.abrir(dto)

        self.assertEqual(servicio.estado, ServicioDiario.Estado.EN_CURSO)
        self.assertEqual(servicio.fecha, timezone.localdate())
        self.assertEqual(servicio.movimientos.count(), 2)

    def test_no_duplica_servicio_mismo_fecha_grupo_turno(self):
        ServicioDiarioService.abrir(
            AbrirServicioDTO(
                grupo="ALFA", turno=ServicioDiario.Turno.DIA,
                tipo_servicio_id=self.tipo_servicio.id,
                abierto_por_id=self.abridor.id,
                autorizado_por_id=self.jefe.id,
            )
        )
        with self.assertRaises(ValidationError):
            ServicioDiarioService.abrir(
                AbrirServicioDTO(
                    grupo="ALFA", turno=ServicioDiario.Turno.DIA,
                    tipo_servicio_id=self.tipo_servicio.id,
                    abierto_por_id=self.abridor.id,
                    autorizado_por_id=self.jefe.id,
                )
            )

    def test_serie_duplicada_en_misma_carga(self):
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.fusil),
                self._mov(self.portador2, self.fusil),  # mismo equipo
            ),
        )
        with self.assertRaises(ValidationError):
            ServicioDiarioService.abrir(dto)

    def test_personal_ya_en_otro_movimiento_activo(self):
        # portador ya está en servicio en un movimiento previo
        MovimientoEquipo.objects.create(
            servicio_diario=ServicioDiario.objects.create(
                fecha=date(2026, 9, 1), grupo=GrupoOperativo.objects.get(nombre="ALFA"),
                turno=ServicioDiario.Turno.DIA, tipo_servicio=self.tipo_servicio,
                abierto_por=self.abridor, autorizado_por=self.jefe, estado=ServicioDiario.Estado.EN_CURSO,
            ),
            personal=self.portador, equipamiento=self.fusil,
            autorizado_por=self.jefe, hora_salida=timezone.now(),
            hora_retorno_prevista=timezone.now(),
        )
        dto = AbrirServicioDTO(
            grupo="BRAVO", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.placa1),  # portador ocupado
            ),
        )
        with self.assertRaises(ValidationError):
            ServicioDiarioService.abrir(dto)

    def test_limite_por_tipo_placa_balistica(self):
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.placa1),
                self._mov(self.portador2, self.placa2),
                self._mov(self.jefe, self.fusil),
            ),
        )
        # portador2 tiene 1 placa, jefe tiene fusil: permitido = 2 placas por persona
        servicio = ServicioDiarioService.abrir(dto)
        self.assertEqual(servicio.movimientos.count(), 3)

    def test_multi_equipos_mismo_personal_en_misma_carga(self):
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.fusil),
                self._mov(self.portador, self.placa1),  # mismo portador, otro equipo
            ),
        )
        servicio = ServicioDiarioService.abrir(dto)
        self.assertEqual(servicio.movimientos.count(), 2)
        self.assertEqual(
            set(servicio.movimientos.values_list("personal_id", flat=True)),
            {self.portador.id},
        )

    def test_equipo_internado_no_sale(self):
        eq = self.fusil
        InternamientoEquipo.objects.create(
            equipamiento=eq, tipo=InternamientoEquipo.Tipo.MANTENIMIENTO,
            origen_internamiento=InternamientoEquipo.Origen.NOVEDAD_ADMIN,
            motivo="Fallo de aguja", fecha_ingreso=timezone.localdate(),
            responsable_recepcion=self.abridor,
        )
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(self._mov(self.portador, eq)),
        )
        with self.assertRaises(ValidationError):
            ServicioDiarioService.abrir(dto)

    def test_origen_no_afectado_exige_motivo(self):
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.fusil, origen="NO_AFECTADO", motivo="")
            ),
        )
        with self.assertRaises(ValidationError):
            ServicioDiarioService.abrir(dto)

    def test_cierre_normal_vs_observado(self):
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(
                self._mov(self.portador, self.fusil),
                self._mov(self.portador2, self.fusil2),
            ),
        )
        servicio = ServicioDiarioService.abrir(dto)

        estados = {}
        for mov in servicio.movimientos.all():
            estados[mov.id] = RetornoEquipoDTO(
                estado=MovimientoEquipo.EstadoSalida.RETORNADO_OK,
                estado_bien=MovimientoEquipo.EstadoBien.BUENO,
            )
        servicio = ServicioDiarioService.cerrar(
            servicio.id, self.jefe.id, estados
        )
        self.assertEqual(servicio.estado, ServicioDiario.Estado.CERRADO)

    def test_cierre_observado_genera_alerta_y_evento(self):
        dto = AbrirServicioDTO(
            grupo="ALFA", tipo_servicio_id=self.tipo_servicio.id,
            abierto_por_id=self.abridor.id, autorizado_por_id=self.jefe.id,
            movimientos=self._ptos(self._mov(self.portador, self.fusil)),
        )
        servicio = ServicioDiarioService.abrir(dto)
        mov = servicio.movimientos.get()

        ServicioDiarioService.cerrar(
            servicio.id, self.jefe.id,
            {mov.id: RetornoEquipoDTO(estado=MovimientoEquipo.EstadoSalida.EXTRAVIADO)},
        )
        servicio.refresh_from_db()
        self.assertEqual(servicio.estado, ServicioDiario.Estado.CERRADO_OBSERVADO)
        self.assertTrue(
            EventoSeguridad.objects.filter(
                tipo=EventoSeguridad.TipoEvento.EQUIPAMIENTO_EXTRAVIADO
            ).exists()
        )
        self.assertTrue(Alerta.objects.filter(tipo="NO_RETORNO").exists())


class InternamientoTests(OperacionesTestCase):
    def test_internar_bloquea_equipo(self):
        intern = InternamientoService.internar(
            InternamientoDTO(
                equipamiento_id=self.fusil.id,
                tipo=InternamientoEquipo.Tipo.MANTENIMIENTO,
                origen_internamiento=InternamientoEquipo.Origen.NOVEDAD_ADMIN,
                motivo="Perno roto",
                responsable_id=self.abridor.id,
            )
        )
        self.assertEqual(intern.estado, InternamientoEquipo.Estado.INTERNADO)
        self.fusil.refresh_from_db()
        self.assertEqual(
            self.fusil.estado, Equipamiento.EstadoEquipamiento.INTERNADO
        )

    def test_internado_en_servicio_no_se_puede_internar(self):
        MovimientoEquipo.objects.create(
            servicio_diario=ServicioDiario.objects.create(
                fecha=timezone.localdate(), grupo=GrupoOperativo.objects.get(nombre="ALFA"),
                turno=ServicioDiario.Turno.DIA, tipo_servicio=self.tipo_servicio,
                abierto_por=self.abridor, autorizado_por=self.jefe,
                estado=ServicioDiario.Estado.EN_CURSO,
            ),
            personal=self.portador, equipamiento=self.fusil,
            autorizado_por=self.jefe, hora_salida=timezone.now(),
            hora_retorno_prevista=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            InternamientoService.internar(
                InternamientoDTO(
                    equipamiento_id=self.fusil.id,
                    tipo=InternamientoEquipo.Tipo.MANTENIMIENTO,
                    origen_internamiento=InternamientoEquipo.Origen.NOVEDAD_ADMIN,
                    motivo="Sin sustento", responsable_id=self.abridor.id,
                )
            )

    def test_reingresar_libera_a_disponible(self):
        intern = InternamientoService.internar(
            InternamientoDTO(
                equipamiento_id=self.fusil.id,
                tipo=InternamientoEquipo.Tipo.MANTENIMIENTO,
                origen_internamiento=InternamientoEquipo.Origen.NOVEDAD_ADMIN,
                motivo="Perno roto", responsable_id=self.abridor.id,
                fecha_egreso_prevista=str(timezone.localdate()),
            )
        )
        InternamientoService.reingresar(
            intern.id, self.jefe.id, observaciones="Reparado"
        )
        intern.refresh_from_db()
        self.fusil.refresh_from_db()
        self.assertEqual(intern.estado, InternamientoEquipo.Estado.REINGRESADO)
        self.assertEqual(
            self.fusil.estado, Equipamiento.EstadoEquipamiento.DISPONIBLE
        )


class EndpointsReportesTests(OperacionesTestCase):
    """Cobertura de endpoints PDF/Excel de reportería (Fase 2.5.5)."""

    def setUp(self) -> None:
        super().setUp()
        from django.contrib.auth.models import User
        from rest_framework.test import APIClient

        from apps.autenticacion.models import PerfilUsuario

        self.client = APIClient()
        self.user = User.objects.create_user("testuser", password="x")
        PerfilUsuario.objects.create(user=self.user, rol=PerfilUsuario.Rol.ARMERO)
        self.client.force_authenticate(self.user)

        self.servicio = ServicioDiarioService.abrir(
            AbrirServicioDTO(
                grupo="ALFA", turno=ServicioDiario.Turno.DIA,
                tipo_servicio_id=self.tipo_servicio.id,
                abierto_por_id=self.abridor.id,
                autorizado_por_id=self.jefe.id,
                movimientos=self._ptos(self._mov(self.portador, self.fusil)),
            )
        )
        from apps.operaciones.models import ComisionServicio

        self.comision = ComisionServicio.objects.create(
            codigo="COM-TEST-001", destino="LIMA", departamento="LIMA",
            fecha_inicio=timezone.localdate(), motivo="Patrullaje",
            responsable=self.jefe, autorizado_por=self.abridor,
        )

    def test_pdf_servicio(self):
        r = self.client.get(f"/api/operaciones/servicios/{self.servicio.pk}/pdf/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertGreater(len(r.content), 1000)

    def test_excel_servicio(self):
        r = self.client.get(f"/api/operaciones/servicios/{self.servicio.pk}/excel/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r["Content-Type"])
        self.assertGreater(len(r.content), 1000)

    def test_pdf_comision_inicio(self):
        r = self.client.get(f"/api/operaciones/comisiones/{self.comision.pk}/pdf/inicio/")
        self.assertEqual(r.status_code, 200)
        self.assertGreater(len(r.content), 1000)

    def test_pdf_comision_seguimiento(self):
        r = self.client.get(f"/api/operaciones/comisiones/{self.comision.pk}/pdf/seguimiento/")
        self.assertEqual(r.status_code, 200)
        self.assertGreater(len(r.content), 1000)

    def test_pdf_comision_cierre(self):
        r = self.client.get(f"/api/operaciones/comisiones/{self.comision.pk}/pdf/cierre/")
        self.assertEqual(r.status_code, 200)
        self.assertGreater(len(r.content), 1000)


class CeleryTasksTests(OperacionesTestCase):
    """Cobertura de las tareas programadas (Fase 2.5.6)."""

    def test_cierre_automatico_servicio_vencido(self):
        from datetime import timedelta

        from apps.operaciones.tasks import cerrar_servicios_vencidos

        s = ServicioDiario.objects.create(
            fecha=timezone.localdate(),
            grupo=GrupoOperativo.objects.get(nombre="ALFA"),
            turno=ServicioDiario.Turno.DIA,
            tipo_servicio=self.tipo_servicio,
            abierto_por=self.abridor,
            autorizado_por=self.jefe,
            estado=ServicioDiario.Estado.EN_CURSO,
        )
        ServicioDiario.objects.filter(pk=s.pk).update(
            fecha_apertura=timezone.now() - timedelta(hours=25)
        )

        self.assertEqual(cerrar_servicios_vencidos(), 1)
        s.refresh_from_db()
        self.assertEqual(s.estado, ServicioDiario.Estado.CERRADO_OBSERVADO)
        self.assertTrue(
            Alerta.objects.filter(
                tipo=Alerta.TipoAlerta.SERVICIO_VENCIDO, resuelta=False
            ).exists()
        )

    def test_alertar_no_retorno(self):
        from datetime import timedelta

        from apps.operaciones.tasks import alertar_no_retorno

        s = ServicioDiario.objects.create(
            fecha=timezone.localdate(),
            grupo=GrupoOperativo.objects.get(nombre="ALFA"),
            turno=ServicioDiario.Turno.DIA,
            tipo_servicio=self.tipo_servicio,
            abierto_por=self.abridor,
            autorizado_por=self.jefe,
            estado=ServicioDiario.Estado.EN_CURSO,
        )
        MovimientoEquipo.objects.create(
            servicio_diario=s,
            personal=self.portador,
            equipamiento=self.fusil,
            autorizado_por=self.jefe,
            hora_salida=timezone.now() - timedelta(hours=6),
            # Margen amplio: el reloj de Windows puede devolver el mismo
            # instante en dos llamadas seguidas y el filtro es estricto (<).
            hora_retorno_prevista=timezone.now() - timedelta(hours=3),
        )

        self.assertEqual(alertar_no_retorno(), 1)
        self.assertTrue(
            Alerta.objects.filter(
                tipo=Alerta.TipoAlerta.NO_RETORNO,
                equipamiento=self.fusil,
                resuelta=False,
            ).exists()
        )
        self.assertTrue(
            EventoSeguridad.objects.filter(
                tipo=EventoSeguridad.TipoEvento.EQUIPAMIENTO_EXTRAVIADO,
                personal=self.portador,
            ).exists()
        )

    def test_alertar_comisiones_vencidas_y_no_iniciadas(self):
        from datetime import timedelta

        from apps.operaciones.models import ComisionServicio
        from apps.operaciones.tasks import alertar_comisiones_vencidas

        ComisionServicio.objects.create(
            codigo="COM-VENC", destino="LIMA", departamento="LIMA",
            fecha_inicio=timezone.localdate() - timedelta(days=4),
            fecha_fin_prevista=timezone.localdate() - timedelta(days=1),
            motivo="Patrullaje", responsable=self.jefe, autorizado_por=self.abridor,
            estado=ComisionServicio.Estado.EN_CURSO,
        )
        ComisionServicio.objects.create(
            codigo="COM-NOINI", destino="CALLAO", departamento="CALLAO",
            fecha_inicio=timezone.localdate() - timedelta(days=5),
            motivo="Patrullaje", responsable=self.jefe, autorizado_por=self.abridor,
            estado=ComisionServicio.Estado.PLANIFICADA,
        )

        self.assertEqual(alertar_comisiones_vencidas(), 2)
        self.assertTrue(
            Alerta.objects.filter(tipo=Alerta.TipoAlerta.COMISION_VENCIDA).exists()
        )
        self.assertTrue(
            Alerta.objects.filter(tipo=Alerta.TipoAlerta.COMISION_NO_INICIADA).exists()
        )

    def test_alertar_internamientos_prolongados(self):
        from datetime import timedelta

        from apps.operaciones.tasks import alertar_internamientos_prolongados

        InternamientoService.internar(
            InternamientoDTO(
                equipamiento_id=self.fusil.id,
                tipo=InternamientoEquipo.Tipo.MANTENIMIENTO,
                origen_internamiento=InternamientoEquipo.Origen.NOVEDAD_ADMIN,
                motivo="Reparación mayor", responsable_id=self.abridor.id,
            )
        )
        InternamientoEquipo.objects.update(
            fecha_ingreso=timezone.localdate() - timedelta(days=40)
        )

        self.assertEqual(alertar_internamientos_prolongados(), 1)
        self.assertTrue(
            Alerta.objects.filter(
                tipo=Alerta.TipoAlerta.INTERNAMIENTO_PROLONGADO,
                equipamiento=self.fusil,
            ).exists()
        )


class ImportacionYPlantillasTests(OperacionesTestCase):
    """Cobertura de plantillas e importación desde documento (Fase 2.5.7)."""

    def setUp(self) -> None:
        super().setUp()
        from django.contrib.auth.models import User
        from io import BytesIO
        from openpyxl import Workbook

        from apps.autenticacion.models import PerfilUsuario

        self.user = User.objects.create_user("imp", password="x")
        PerfilUsuario.objects.create(user=self.user, rol=PerfilUsuario.Rol.ARMERO)
        self.Workbook = Workbook
        self.BytesIO = BytesIO

        from rest_framework.test import APIClient

        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _documento_servicio(self) -> bytes:
        wb = self.Workbook()
        ws = wb.active
        ws.title = "CABECERA"
        ws["A1"] = "SERVICIO DIARIO SIGARM"
        ws["B3"] = "2026-09-20"
        ws["B4"] = "ALFA"
        ws["B5"] = "DIA"
        ws["B6"] = "PATRULLAJE"
        ws["B7"] = self.abridor.cip
        ws["B8"] = self.jefe.cip
        ws2 = wb.create_sheet("DETALLE")
        ws2.append(
            ["N°", "CIP", "GRADO", "NOMBRES Y APELLIDOS", "TIPO EQUIPO",
             "MARCA", "MODELO", "N° SERIE", "ORIGEN", "MOTIVO",
             "HORA SALIDA", "HORA RETORNO", "OBSERVACIONES"]
        )
        ws2.append(
            [1, self.portador.cip, "ST3 PNP", "BALBOA", "FUSIL",
             "IWI", "ARAD 5", self.fusil.numero_serie, "AFECTADO", "",
             "06:00", "22:00", ""]
        )
        buf = self.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf.getvalue()

    def test_descargar_plantillas(self):
        for url in ("/api/operaciones/plantillas/servicio/", "/api/operaciones/plantillas/comision/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200)
            self.assertIn("spreadsheetml", r["Content-Type"])
            self.assertGreater(len(r.content), 1000)

    def test_importar_servicio_sin_archivo(self):
        r = self.client.post("/api/operaciones/importar/servicio/", {})
        self.assertEqual(r.status_code, 400)

    def test_importar_servicio_ok(self):
        from rest_framework.test import APIClient
        from django.core.files.uploadedfile import SimpleUploadedFile

        archivo = SimpleUploadedFile("SERVICIO_2026-09-20_ALFA.xlsx", self._documento_servicio())
        r = self.client.post(
            "/api/operaciones/importar/servicio/", {"archivo": archivo}, format="multipart"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["cabecera"]["grupo"], "ALFA")
        self.assertEqual(len(r.data["detalle"]), 1)
        self.assertEqual(r.data["errores"], [])

    def test_importar_comision_extension_invalida(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        archivo = SimpleUploadedFile("nota.txt", b"hola")
        r = self.client.post(
            "/api/operaciones/importar/comision/", {"archivo": archivo}, format="multipart"
        )
        self.assertEqual(r.status_code, 400)