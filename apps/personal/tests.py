"""Pruebas del modulo de bajas de personal."""

from __future__ import annotations

from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.personal.models import Categoria, Grado, Personal, RetiroPersonal
from apps.personal.services import (
    RetiroPersonalDTO,
    RetiroPersonalItemDTO,
    RetiroPersonalService,
)
from apps.autenticacion.models import PerfilUsuario
from apps.afectaciones.models import Afectacion
from apps.armamento.models import TipoEquipamiento, Equipamiento


class RetiroPersonalTests(TestCase):
    def setUp(self) -> None:
        self.categoria = Categoria.objects.create(nombre="Sub Oficial")
        self.grado = Grado.objects.create(
            categoria=self.categoria, nombre="ST3 PNP", orden_jerarquico=1
        )
        self.personal = Personal.objects.create(
            cip="30000001", dni="90000001", nombres="PORTA",
            apellidos="DOR DE PRUEBA", categoria=self.categoria, grado=self.grado,
        )
        self.personal2 = Personal.objects.create(
            cip="30000002", dni="90000002", nombres="SEGUNDO",
            apellidos="EFECTIVO", categoria=self.categoria, grado=self.grado,
        )

    def _movimiento(self, ids, **extra) -> RetiroPersonalDTO:
        kwargs = dict(
            motivo_tipo="CAMBIO_UNIDAD",
            unidad_destino="UNIDAD X",
            documento_tipo="ACTA",
            documento_numero="ACTA-TEST-001",
            documento_fecha=date(2026, 11, 29),
            motivo="Prueba de baja de personal",
            items=tuple(RetiroPersonalItemDTO(personal_id=i) for i in ids),
        )
        kwargs.update(extra)
        return RetiroPersonalDTO(**kwargs)

    def test_retiro_marca_al_personal_como_retirado(self) -> None:
        retiro = RetiroPersonalService.registrar(
            self._movimiento([self.personal.id])
        )
        self.personal.refresh_from_db()
        self.assertEqual(self.personal.estado, Personal.EstadoOperativo.RETIRADO)
        self.assertEqual(retiro.items.count(), 1)
        item = retiro.items.first()
        self.assertEqual(item.estado_anterior, "ACTIVO")
        self.assertEqual(item.estado_nuevo, "RETIRADO")
        self.assertEqual(item.cip, self.personal.cip)

    def test_retiro_en_bloque(self) -> None:
        retiro = RetiroPersonalService.registrar(
            self._movimiento([self.personal.id, self.personal2.id])
        )
        self.assertEqual(retiro.items.count(), 2)
        self.personal.refresh_from_db()
        self.personal2.refresh_from_db()
        self.assertEqual(self.personal.estado, Personal.EstadoOperativo.RETIRADO)
        self.assertEqual(self.personal2.estado, Personal.EstadoOperativo.RETIRADO)

    def test_retiro_con_afectacion_activa_es_rechazado(self) -> None:
        tipo = TipoEquipamiento.objects.create(nombre="Casco", requiere_numero_serie=True)
        equipo = Equipamiento.objects.create(
            tipo=tipo, modelo="C1", numero_serie="S-1",
            estado=Equipamiento.EstadoEquipamiento.ASIGNADO,
        )
        Afectacion.objects.create(
            personal=self.personal, equipamiento=equipo, cantidad=1,
            estado="ACTIVA",
        )

        with self.assertRaises(ValidationError):
            RetiroPersonalService.registrar(self._movimiento([self.personal.id]))

        self.personal.refresh_from_db()
        self.assertEqual(self.personal.estado, Personal.EstadoOperativo.ACTIVO)

    def test_retiro_ya_retirado_es_rechazado(self) -> None:
        RetiroPersonalService.registrar(self._movimiento([self.personal.id]))
        with self.assertRaises(ValidationError):
            RetiroPersonalService.registrar(self._movimiento([self.personal.id]))

    def test_retiro_rechaza_duplicados(self) -> None:
        with self.assertRaises(ValidationError):
            RetiroPersonalService.registrar(
                self._movimiento([self.personal.id, self.personal.id])
            )

    def test_retiro_rechaza_sin_items(self) -> None:
        with self.assertRaises(ValidationError):
            RetiroPersonalService.registrar(self._movimiento([]))

    def test_retiro_guarda_snapshot_y_documento(self) -> None:
        retiro = RetiroPersonalService.registrar(
            self._movimiento(
                [self.personal.id],
                unidad_destino="UNIDAD Y",
                observaciones="Obs. de prueba",
            )
        )
        self.assertEqual(retiro.unidad_destino, "UNIDAD Y")
        self.assertEqual(retiro.documento_numero, "ACTA-TEST-001")
        self.assertEqual(retiro.motivo, "Prueba de baja de personal")
        self.assertEqual(retiro.observaciones, "Obs. de prueba")
        item = retiro.items.first()
        self.assertFalse(item.tenia_novedad)
        self.assertFalse(item.tenia_afectaciones)

    def test_retiro_registra_novedad_pendiente_en_snapshot(self) -> None:
        self.personal.tiene_novedad_pendiente = True
        self.personal.save(update_fields=["tiene_novedad_pendiente"])
        retiro = RetiroPersonalService.registrar(self._movimiento([self.personal.id]))
        self.assertTrue(retiro.items.first().tenia_novedad)


class RetiroPersonalAPITests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.categoria = Categoria.objects.create(nombre="Sub Oficial")
        self.grado = Grado.objects.create(
            categoria=self.categoria, nombre="ST3 PNP", orden_jerarquico=1
        )
        from django.contrib.auth.models import User

        self.personal = Personal.objects.create(
            cip="30000003", dni="90000003", nombres="API", apellidos="TEST",
            categoria=self.categoria, grado=self.grado,
        )
        self.user = User.objects.create_user("testuser", password="x")
        PerfilUsuario.objects.create(user=self.user, rol=PerfilUsuario.Rol.ARMERO)
        self.client.force_authenticate(self.user)

    def test_api_registrar_retiro(self) -> None:
        payload = {
            "motivo_tipo": "CAMBIO_UNIDAD",
            "unidad_destino": "UNIDAD Z",
            "documento_tipo": "ACTA",
            "documento_numero": "ACTA-API-001",
            "documento_fecha": "2026-11-29",
            "motivo": "Baja via API",
            "items": [{"personal_id": self.personal.id, "observacion": "obs"}],
        }
        resp = self.client.post("/api/personal/retiros/", payload, format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.personal.refresh_from_db()
        self.assertEqual(self.personal.estado, Personal.EstadoOperativo.RETIRADO)
        self.assertEqual(resp.data["total_personas"], 1)

    def test_api_listado(self) -> None:
        RetiroPersonalService.registrar(
            RetiroPersonalDTO(
                motivo_tipo="CESE",
                documento_tipo="OFICIO",
                documento_numero="OF-1",
                documento_fecha=date(2026, 11, 29),
                motivo="Cese",
                items=(RetiroPersonalItemDTO(personal_id=self.personal.id),),
            )
        )
        resp = self.client.get("/api/personal/retiros/")
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(resp.data.get("count", len(resp.data)), 1)

    def test_api_sin_rol_devuelve_403(self) -> None:
        from django.contrib.auth.models import User

        anon = User.objects.create_user("anon", password="x")
        self.client.force_authenticate(anon)
        resp = self.client.get("/api/personal/retiros/")
        self.assertEqual(resp.status_code, 403)
