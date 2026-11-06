"""
Importa datos desde la base SIGARM_GRECCO (db.sqlite3) a GRECCOCLAUDE.

Mapeo de esquemas:
  SIGARM_GRECCO                    →  GRECCOCLAUDE
  ─────────────────────────────────────────────────
  personal_categoriapersonal       →  personal_categoria
  personal_grado                   →  personal_grado
  armamento_categoriaequipo        →  (se mapea a TipoEquipamiento)
  armamento_itemcatalogo           →  (se mapea a TipoEquipamiento + Equipamiento.modelo)
  armamento_iteminventario         →  armamento_equipamiento
"""

from __future__ import annotations

import sqlite3
from collections import OrderedDict
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent


class Command(BaseCommand):
    help = "Importa datos desde la base SIGARM_GRECCO (db.sqlite3)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default=str(
                BASE_DIR.parent / "PNP" / "SIGARM_GRECCO" / "db.sqlite3"
            ),
            help="Ruta a la base SQLite de SIGARM_GRECCO",
        )

    def handle(self, *args, **options):
        source_path = Path(options["source"])
        if not source_path.exists():
            self.stderr.write(f"ERROR: No se encuentra {source_path}")
            return

        self.stdout.write(f"Importando desde: {source_path}")
        conn = sqlite3.connect(str(source_path))
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        self._importar_categorias_personal(c)
        self._importar_grados(c)
        self._importar_tipos_equipamiento(c)
        self._importar_equipamiento(c)

        conn.close()
        self.stdout.write(self.style.SUCCESS("Importación completada."))

    # ------------------------------------------------------------------
    # personal_categoria
    # ------------------------------------------------------------------
    @transaction.atomic
    def _importar_categorias_personal(self, c):
        from apps.personal.models import Categoria

        c.execute("SELECT * FROM personal_categoriapersonal WHERE activo=1")
        filas = c.fetchall()
        creadas = 0
        for f in filas:
            _, creada = Categoria.objects.get_or_create(
                nombre=f["nombre"],
                defaults={"descripcion": f["descripcion"] or ""},
            )
            if creada:
                creadas += 1
        self.stdout.write(f"  Categorías personal: {creadas} creadas, {len(filas) - creadas} existentes")

    # ------------------------------------------------------------------
    # personal_grado
    # ------------------------------------------------------------------
    @transaction.atomic
    def _importar_grados(self, c):
        from apps.personal.models import Categoria, Grado

        c.execute("SELECT * FROM personal_grado WHERE activo=1")
        filas = c.fetchall()
        creados = 0
        for f in filas:
            # Asignamos todos los grados a la primera categoría (Personal de Comando)
            categoria = Categoria.objects.first()
            if not categoria:
                self.stderr.write("  ERROR: No hay categorías de personal")
                return
            _, creado = Grado.objects.get_or_create(
                nombre=f["nombre"],
                defaults={
                    "categoria": categoria,
                    "orden_jerarquico": f["nivel"],
                },
            )
            if creado:
                creados += 1
        self.stdout.write(f"  Grados: {creados} creados, {len(filas) - creados} existentes")

    # ------------------------------------------------------------------
    # armamento_tipoequipamiento → TipoEquipamiento
    # ------------------------------------------------------------------
    @transaction.atomic
    def _importar_tipos_equipamiento(self, c):
        from apps.armamento.models import TipoEquipamiento

        c.execute("SELECT * FROM armamento_itemcatalogo WHERE activo=1")
        items = c.fetchall()

        # Generamos nombres de tipo normalizados desde itemcatalogo.nombre
        # Ej: "Pistola SIG SAUER SP-2022" → "Pistola"
        #     "Fusil Automatico IWI ARAD 5" → "Fusil"
        #     "Linterna Táctica" → "Linterna"
        tipo_map: dict[str, dict] = OrderedDict()

        for item in items:
            nombre_tipo = self._normalizar_tipo(item["nombre"])
            if nombre_tipo not in tipo_map:
                tipo_map[nombre_tipo] = {
                    "requiere_serie": item["tipo_registro"] == "SERIADO",
                    "descripcion": item["nombre"],
                }

        creados = 0
        for nombre, info in tipo_map.items():
            _, creado = TipoEquipamiento.objects.get_or_create(
                nombre=nombre,
                defaults={
                    "requiere_numero_serie": info["requiere_serie"],
                    "descripcion": info["descripcion"],
                },
            )
            if creado:
                creados += 1
        self.stdout.write(f"  Tipos equipamiento: {creados} creados, {len(tipo_map) - creados} existentes")

    @staticmethod
    def _normalizar_tipo(nombre: str) -> str:
        """Extrae el tipo genérico del nombre del item catalogo."""
        nombre_lower = nombre.lower()
        if "fusil" in nombre_lower:
            return "Fusil"
        if "pistola" in nombre_lower:
            return "Pistola"
        if "carabina" in nombre_lower:
            return "Carabina"
        if "grillete" in nombre_lower or "esposa" in nombre_lower:
            return "Grillete"
        if "mira" in nombre_lower or "reflex" in nombre_lower:
            return "Mira"
        if "linterna" in nombre_lower:
            return "Linterna"
        if "placa" in nombre_lower:
            return "Placa Balística"
        if "casco" in nombre_lower:
            return "Casco Balístico"
        if "escudo" in nombre_lower:
            return "Escudo Balístico"
        return nombre.split(" ")[0]

    # ------------------------------------------------------------------
    # armamento_iteminventario → Equipamiento
    # ------------------------------------------------------------------
    @transaction.atomic
    def _importar_equipamiento(self, c):
        from apps.armamento.models import Equipamiento, TipoEquipamiento

        c.execute("SELECT * FROM armamento_iteminventario WHERE activo=1")
        items = c.fetchall()
        creados = 0
        omitidos = 0

        # Cache de tipos
        tipos = {t.nombre: t for t in TipoEquipamiento.objects.all()}
        catalog_map = self._get_catalog_type_map(c)

        for item in items:
            catalogo_id = item["item_catalogo_id"]
            tipo_nombre = catalog_map.get(catalogo_id)
            if not tipo_nombre or tipo_nombre not in tipos:
                omitidos += 1
                continue

            tipo = tipos[tipo_nombre]
            numero_serie = item["numero_serie"] or ""
            modelo = self._get_modelo(c, catalogo_id)

            # Mapear estado
            estado = self._mapear_estado(item["estado"], item["condicion"])

            # Para items tipo LOTE (sin serie, como linternas)
            es_lote = item["numero_serie"] is None or item["numero_serie"] == ""

            if es_lote and tipo.requiere_numero_serie is False:
                # Es un lote - usar stock_disponible
                stock = item["stock_actual"] or 0
                if stock > 0:
                    Equipamiento.objects.create(
                        tipo=tipo,
                        modelo=modelo,
                        numero_serie=None,
                        estado=estado,
                        stock_disponible=stock,
                        lote_codigo=f"LOTE-{catalogo_id}",
                    )
                    creados += 1
            elif not es_lote:
                # Es un item serializado
                # Verificar si ya existe por número de serie (dentro del tipo)
                if Equipamiento.objects.filter(
                    tipo=tipo, numero_serie=numero_serie
                ).exists():
                    omitidos += 1
                    continue
                Equipamiento.objects.create(
                    tipo=tipo,
                    modelo=modelo,
                    numero_serie=numero_serie,
                    estado=estado,
                    stock_disponible=None,
                    lote_codigo=None,
                )
                creados += 1

        self.stdout.write(f"  Equipamiento: {creados} creados, {omitidos} omitidos")

    def _get_catalog_type_map(self, c):
        """Mapea item_catalogo_id → nombre de tipo."""
        c.execute("SELECT * FROM armamento_itemcatalogo WHERE activo=1")
        items = c.fetchall()
        return {item["id"]: self._normalizar_tipo(item["nombre"]) for item in items}

    @staticmethod
    def _get_modelo(c, catalogo_id):
        c.execute(
            "SELECT modelo FROM armamento_itemcatalogo WHERE id=?", (catalogo_id,)
        )
        row = c.fetchone()
        return row["modelo"] if row and row["modelo"] else ""

    @staticmethod
    def _mapear_estado(estado_origen: str, condicion: str) -> str:
        if estado_origen == "MANTENIMIENTO":
            return "MANTENIMIENTO"
        if estado_origen == "ASIGNADO":
            return "ASIGNADO"
        if estado_origen == "BAJA":
            return "BAJA"
        return "DISPONIBLE"
