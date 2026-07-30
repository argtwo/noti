"""Voz vía SAPI de Windows (offline, sin descargas)."""

from __future__ import annotations

import logging

from ..config import Config
from . import MotorVoz, limpiar_para_voz

log = logging.getLogger(__name__)

# nivel 1-5 del usuario -> escala SAPI (-10..10)
_ESCALA = {1: -3, 2: -1, 3: 1, 4: 3, 5: 5}


class MotorSapi(MotorVoz):
    nombre = "sapi"

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._voz = None
        self._init()

    def _init(self) -> None:
        try:
            import win32com.client
        except ImportError:
            log.info("pywin32 no instalado; SAPI no disponible.")
            return
        try:
            voz = win32com.client.Dispatch("SAPI.SpVoice")
            catalogo = voz.GetVoices()
            for i in range(catalogo.Count):
                item = catalogo.Item(i)
                if self.cfg.voz_sapi.lower() in item.GetDescription().lower():
                    voz.Voice = item
                    break
            voz.Volume = 100
            self._voz = voz
            self.velocidad(self.cfg.velocidad_sapi)
        except Exception as e:  # COM lanza excepciones muy variadas
            log.warning("No se pudo inicializar SAPI: %s", e)
            self._voz = None

    def disponible(self) -> bool:
        return self._voz is not None

    def velocidad(self, nivel: int) -> None:
        if self._voz is not None:
            self._voz.Rate = _ESCALA.get(nivel, 1)

    def hablar(self, texto: str) -> None:
        if self._voz is None:
            return
        limpio = limpiar_para_voz(texto)
        if limpio:
            self._voz.Speak(limpio)

    def detener(self) -> None:
        if self._voz is not None:
            # 2 = SVSFPurgeBeforeSpeak: vacía la cola pendiente
            self._voz.Speak("", 2)
