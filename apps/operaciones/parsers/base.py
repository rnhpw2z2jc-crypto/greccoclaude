"""
Tipos base del módulo de parsers de documentos del módulo OPERACIONES.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ParserError(Exception):
    """Error de parseo: estructura de documento inesperada."""


class BaseParser(ABC):
    """
    Contrato común de los parsers.

    `parse` retorna un dict con:
    {
        "cabecera": {...},
        "detalle"/"nomina"/"equipos": [...],
        "errores": [{"fila": N, "campo": "...", "msg": "..."}],
    }
    """

    @abstractmethod
    def parse(self, file_path: str) -> dict:
        raise NotImplementedError