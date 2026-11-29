"""Tests del módulo de armamento: ALTAS/BAJAS del inventario.

Cubren las reglas de negocio del servicio (serie vs. lote, bajas parciales,
reingresos y equipos no disponibles) y los endpoints de la API.
"""

from __future__ import annotations

from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient, APITestCase

from apps.armamento.models import (
    Equipamiento,
    MovimientoInventario,
    TipoEquipamiento,
)
from apps.afectaciones.models import Afectacion
from apps.armamento.services import (
    AltaInventarioItemDTO,
    BajaInventarioItemDTO,
    MovimientoInventarioService,
    RegistrarMovimientoDTO,
)
from apps.autenticacion.models import PerfilUsuario
from apps.personal.models import Categoria, Grado, Personal


def _movimiento(items, tipo=MovimientoInventario.Tipo.ALTA) -> RegistrarMovimientoDTO:
    return RegistrarMovimientoDTO(
        motivo="Motivo de prueba",
        documento_tipo=MovimientoInventario.TipoDocumento.ACTA,
        documento_numero="ACTA-2026-9999",
        documento_fecha=date(2026, 11, 29),
        items=items,
    )


class MovimientoInventarioServiceTest(TestCase):
    def setUp(self) -> None:
        self.tipo_serie = TipoEquipamiento.objects.create(
            nombre="Fusil", requiere_numero_serie=True
        )
        self.tipo_lote = TipoEquipamiento.objects.create(
            nombre="Linterna", requiere_numero_serie=False
        )

    def test_alta_con_serie_crea_equipo_y_movimiento(self) -> None:
        movimiento = MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_serie.id,
                        modelo="ARAD 5",
                        marca="IWI",
                        numero_serie="SER-001",
                    )
                ]
            )
        )

        equipo = Equipamiento.objects.get(numero_serie="SER-001")
        self.assertEqual(equipo.estado, Equipamiento.EstadoEquipamiento.DISPONIBLE)
        self.assertEqual(movimiento.tipo, MovimientoInventario.Tipo.ALTA)
        self.assertEqual(movimiento.items.count(), 1)
        self.assertEqual(movimiento.items.first().numero_serie, "SER-001")
        self.assertEqual(movimiento.total_unidades, 1)

    def test_alta_lote_suma_stock_y_reutiliza_registro(self) -> None:
        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_lote.id,
                        modelo="TL6",
                        cantidad=5,
                        lote_codigo="LOTE-1",
                    )
                ]
            )
        )
        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_lote.id,
                        modelo="TL6",
                        cantidad=3,
                        lote_codigo="LOTE-1",
                    )
                ]
            )
        )

        self.assertEqual(Equipamiento.objects.count(), 1)
        equipo = Equipamiento.objects.get()
        self.assertEqual(equipo.stock_disponible, 8)

    def test_alta_serie_duplicada_activa_es_rechazada(self) -> None:
        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_serie.id,
                        modelo="ARAD 5",
                        numero_serie="SER-002",
                    )
                ]
            )
        )

        with self.assertRaises(ValidationError):
            MovimientoInventarioService.registrar_alta(
                _movimiento(
                    [
                        AltaInventarioItemDTO(
                            tipo_equipamiento_id=self.tipo_serie.id,
                            modelo="ARAD 5",
                            numero_serie="SER-002",
                        )
                    ]
                )
            )

    def test_reingreso_de_serie_dada_de_baja_la_reactiva(self) -> None:
        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_serie.id,
                        modelo="ARAD 5",
                        numero_serie="SER-003",
                    )
                ]
            )
        )
        equipo = Equipamiento.objects.get(numero_serie="SER-003")

        MovimientoInventarioService.registrar_baja(
            _movimiento(
                [BajaInventarioItemDTO(equipamiento_id=equipo.id)],
                tipo=MovimientoInventario.Tipo.BAJA,
            )
        )
        self.assertEqual(
            Equipamiento.objects.get(pk=equipo.id).estado,
            Equipamiento.EstadoEquipamiento.BAJA,
        )

        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_serie.id,
                        modelo="ARAD 5",
                        numero_serie="SER-003",
                    )
                ]
            )
        )
        self.assertEqual(
            Equipamiento.objects.get(pk=equipo.id).estado,
            Equipamiento.EstadoEquipamiento.DISPONIBLE,
        )
        self.assertEqual(Equipamiento.objects.count(), 1)

    def test_baja_parcial_de_lote_descuenta_stock(self) -> None:
        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_lote.id,
                        modelo="TL6",
                        cantidad=10,
                        lote_codigo="LOTE-2",
                    )
                ]
            )
        )
        equipo = Equipamiento.objects.get()

        MovimientoInventarioService.registrar_baja(
            _movimiento(
                [BajaInventarioItemDTO(equipamiento_id=equipo.id, cantidad=4)],
                tipo=MovimientoInventario.Tipo.BAJA,
            )
        )

        equipo.refresh_from_db()
        self.assertEqual(equipo.stock_disponible, 6)
        self.assertEqual(equipo.estado, Equipamiento.EstadoEquipamiento.DISPONIBLE)

    def test_baja_total_de_lote_lo_marca_baja(self) -> None:
        MovimientoInventarioService.registrar_alta(
            _movimiento(
                [
                    AltaInventarioItemDTO(
                        tipo_equipamiento_id=self.tipo_lote.id,
                        modelo="TL6",
                        cantidad=2,
                        lote_codigo="LOTE-3",
                    )
                ]
            )
        )
        equipo = Equipamiento.objects.get()

        MovimientoInventarioService.registrar_baja(
            _movimiento(
                [BajaInventarioItemDTO(equipamiento_id=equipo.id, cantidad=2)],
                tipo=MovimientoInventario.Tipo.BAJA,
            )
        )

        equipo.refresh_from_db()
        self.assertEqual(equipo.stock_disponible, 0)
        self.assertEqual(equipo.estado, Equipamiento.EstadoEquipamiento.BAJA)

    def test_baja_de_equipo_asignado_es_rechazada(self) -> None:
        equipo = Equipamiento.objects.create(
            tipo=self.tipo_serie,
            modelo="ARAD 5",
            numero_serie="SER-004",
            estado=Equipamiento.EstadoEquipamiento.ASIGNADO,
        )

        with self.assertRaises(ValidationError):
            MovimientoInventarioService.registrar_baja(
                _movimiento(
                    [BajaInventarioItemDTO(equipamiento_id=equipo.id)],
                    tipo=MovimientoInventario.Tipo.BAJA,
                )
            )

    def test_baja_de_lote_con_afectacion_activa_es_rechazada(self) -> None:
        categoria = Categoria.objects.create(nombre="Sub Oficial")
        grado = Grado.objects.create(
            categoria=categoria, nombre="ST3 PNP", orden_jerarquico=1
        )
        personal = Personal.objects.create(
            cip="30000001",
            dni="90000001",
            nombres="PORTA",
            apellidos="DOR DE PRUEBA",
            categoria=categoria,
            grado=grado,
        )
        equipo = Equipamiento.objects.create(
            tipo=self.tipo_lote,
            modelo="TL6",
            stock_disponible=3,
            lote_codigo="LOTE-5",
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
        )
        Afectacion.objects.create(
            personal=personal, equipamiento=equipo, cantidad=1
        )

        with self.assertRaises(ValidationError):
            MovimientoInventarioService.registrar_baja(
                _movimiento(
                    [BajaInventarioItemDTO(equipamiento_id=equipo.id, cantidad=1)],
                    tipo=MovimientoInventario.Tipo.BAJA,
                )
            )

    def test_baja_de_lote_excede_stock_es_rechazada(self) -> None:
        equipo = Equipamiento.objects.create(
            tipo=self.tipo_lote,
            modelo="TL6",
            stock_disponible=3,
            lote_codigo="LOTE-4",
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
        )

        with self.assertRaises(ValidationError):
            MovimientoInventarioService.registrar_baja(
                _movimiento(
                    [BajaInventarioItemDTO(equipamiento_id=equipo.id, cantidad=4)],
                    tipo=MovimientoInventario.Tipo.BAJA,
                )
            )


class MovimientoInventarioAPITest(APITestCase):
    def setUp(self) -> None:
        self.tipo_serie = TipoEquipamiento.objects.create(
            nombre="Fusil", requiere_numero_serie=True
        )
        self.tipo_lote = TipoEquipamiento.objects.create(
            nombre="Linterna", requiere_numero_serie=False
        )
        self.user = User.objects.create_user(
            username="armero_test", password="ClaveSegura2026"
        )
        PerfilUsuario.objects.create(user=self.user, rol=PerfilUsuario.Rol.ARMERO)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _payload(self, items, tipo="ALTA") -> dict:
        return {
            "tipo": tipo,
            "motivo": "Movimiento de prueba API",
            "documento_tipo": "ACTA",
            "documento_numero": "ACTA-2026-8888",
            "documento_fecha": "2026-11-29",
            "items": items,
        }

    def test_post_altas_registra_movimiento(self) -> None:
        respuesta = self.client.post(
            "/api/armamento/movimientos/altas/",
            self._payload(
                [
                    {
                        "tipo_equipamiento_id": self.tipo_serie.id,
                        "modelo": "ARAD 5",
                        "marca": "IWI",
                        "numero_serie": "API-001",
                    }
                ]
            ),
            format="json",
        )

        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertEqual(respuesta.data["tipo"], "ALTA")
        self.assertEqual(respuesta.data["registrado_por"], self.user.id)
        self.assertEqual(len(respuesta.data["items"]), 1)
        self.assertTrue(
            Equipamiento.objects.filter(numero_serie="API-001").exists()
        )

    def test_post_bajas_registra_movimiento(self) -> None:
        equipo = Equipamiento.objects.create(
            tipo=self.tipo_serie,
            modelo="ARAD 5",
            numero_serie="API-002",
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE,
        )

        respuesta = self.client.post(
            "/api/armamento/movimientos/bajas/",
            self._payload([{"equipamiento_id": equipo.id}], tipo="BAJA"),
            format="json",
        )

        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        equipo.refresh_from_db()
        self.assertEqual(equipo.estado, Equipamiento.EstadoEquipamiento.BAJA)

    def test_post_bajas_de_asignado_devuelve_400(self) -> None:
        equipo = Equipamiento.objects.create(
            tipo=self.tipo_serie,
            modelo="ARAD 5",
            numero_serie="API-003",
            estado=Equipamiento.EstadoEquipamiento.ASIGNADO,
        )

        respuesta = self.client.post(
            "/api/armamento/movimientos/bajas/",
            self._payload([{"equipamiento_id": equipo.id}], tipo="BAJA"),
            format="json",
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("error", respuesta.data)

    def test_listado_devuelve_movimientos(self) -> None:
        self.client.post(
            "/api/armamento/movimientos/altas/",
            self._payload(
                [
                    {
                        "tipo_equipamiento_id": self.tipo_lote.id,
                        "modelo": "TL6",
                        "cantidad": 4,
                        "lote_codigo": "API-LOTE",
                    }
                ]
            ),
            format="json",
        )

        respuesta = self.client.get("/api/armamento/movimientos/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data["count"], 1)

    def test_usuario_sin_rol_no_puede_operar(self) -> None:
        sin_rol = User.objects.create_user(username="sin_rol", password="ClaveSegura2026")
        cliente = APIClient()
        cliente.force_authenticate(sin_rol)

        respuesta = cliente.get("/api/armamento/movimientos/")
        self.assertEqual(respuesta.status_code, 403)
