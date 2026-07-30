"""Voz neuronal Piper (offline, mejor calidad, requiere descargar el modelo)."""

from __future__ import annotations

import io
import logging
import wave

from ..config import Config
from . import MotorVoz, limpiar_para_voz

log = logging.getLogger(__name__)

# El modelo se carga una sola vez por proceso: tarda ~2 s.
_VOZ_CACHE = {}


class MotorPiper(MotorVoz):
    nombre = "piper"

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._voz = None
        self._sd = None
        self._np = None
        self._init()

    def _init(self) -> None:
        ruta = self.cfg.ruta_piper
        if not ruta.exists():
            log.info(
                "Modelo Piper no encontrado en %s. Descárgalo con: "
                "python scripts/descargar_voz.py",
                ruta,
            )
            return
        try:
            import numpy as np
            import sounddevice as sd
            from piper import PiperVoice
        except ImportError as e:
            log.info("Dependencias de Piper ausentes (%s). Instala: pip install 'noti[voz]'", e)
            return

        self._np, self._sd = np, sd
        try:
            if str(ruta) not in _VOZ_CACHE:
                print("  Cargando modelo Piper (primera vez, ~2 s)...")
                _VOZ_CACHE[str(ruta)] = PiperVoice.load(str(ruta))
            self._voz = _VOZ_CACHE[str(ruta)]
        except Exception as e:
            log.warning("No se pudo cargar Piper: %s", e)
            self._voz = None

    def disponible(self) -> bool:
        return self._voz is not None

    def hablar(self, texto: str) -> None:
        if self._voz is None:
            return
        limpio = limpiar_para_voz(texto)
        if not limpio:
            return
        try:
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as wav:
                self._voz.synthesize_wav(limpio, wav)
            buffer.seek(0)
            with wave.open(buffer, "rb") as wav:
                frecuencia = wav.getframerate()
                marcos = wav.readframes(wav.getnframes())
            audio = self._np.frombuffer(marcos, dtype=self._np.int16)
            audio = audio.astype(self._np.float32) / 32768.0
            self._sd.play(audio, samplerate=frecuencia)
            self._sd.wait()
        except Exception as e:
            log.warning("Error reproduciendo con Piper: %s", e)

    def detener(self) -> None:
        if self._sd is not None:
            self._sd.stop()
