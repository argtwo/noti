"""Motores de texto a voz, todos offline.

`crear_motor` devuelve siempre un objeto utilizable: si el motor pedido no está
disponible cae a `MotorNulo`, de modo que el resto del programa nunca tiene que
comprobar si hay voz o no.
"""

from __future__ import annotations

import re

from ..config import Config

_MARKDOWN = (
    (re.compile(r"```.*?```", re.DOTALL), ""),
    (re.compile(r"`([^`]*)`"), r"\1"),
    (re.compile(r"\*{1,3}([^*]+)\*{1,3}"), r"\1"),
    (re.compile(r"^#{1,6}\s*", re.MULTILINE), ""),
    (re.compile(r"^>\s*", re.MULTILINE), ""),
    (re.compile(r"\[([^\]]+)\]\([^)]+\)"), r"\1"),
    (re.compile(r"https?://\S+"), ""),
    (re.compile(r"^\s*[-*+]\s+", re.MULTILINE), ""),
    (re.compile(r"^\s*\|.*\|\s*$", re.MULTILINE), ""),
    (re.compile(r"^[=\-]{3,}$", re.MULTILINE), ""),
    (re.compile(r"\n{3,}"), "\n\n"),
    (re.compile(r"[ \t]{2,}"), " "),
)


def limpiar_para_voz(texto: str) -> str:
    """Quita el marcado que suena mal al leerse en voz alta."""
    for patron, reemplazo in _MARKDOWN:
        texto = patron.sub(reemplazo, texto)
    return texto.strip()


class MotorVoz:
    nombre = "base"

    def disponible(self) -> bool:
        return False

    def hablar(self, texto: str) -> None:
        raise NotImplementedError

    def detener(self) -> None:
        pass


class MotorNulo(MotorVoz):
    nombre = "ninguno"

    def disponible(self) -> bool:
        return True

    def hablar(self, texto: str) -> None:
        pass


def crear_motor(nombre: str, cfg: Config) -> MotorVoz:
    """Instancia el motor pedido; si falla, devuelve `MotorNulo`."""
    nombre = (nombre or "ninguno").lower()

    if nombre == "sapi":
        from .sapi import MotorSapi

        motor = MotorSapi(cfg)
    elif nombre == "piper":
        from .piper import MotorPiper

        motor = MotorPiper(cfg)
    else:
        return MotorNulo()

    if not motor.disponible():
        return MotorNulo()
    return motor
