"""Cliente ligero para Ollama.

Cubre `/api/generate`, `/api/chat` y `/api/tags`, con soporte para los modelos
de razonamiento (gpt-oss, qwen3.x), que devuelven el bloque de pensamiento en
un campo `thinking` separado del contenido final.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

import requests

from ..config import Config


class OllamaNoDisponible(RuntimeError):
    """Ollama no responde en el host configurado."""


@dataclass
class Respuesta:
    texto: str
    pensamiento: str = ""
    modelo: str = ""


class ClienteOllama:
    def __init__(self, cfg: Config, modelo: str | None = None):
        self.cfg = cfg
        self.modelo = modelo or cfg.modelo

    # ------------------------------------------------------------------ #
    # Introspección
    # ------------------------------------------------------------------ #

    def disponible(self) -> bool:
        try:
            requests.get(self.cfg.url_tags, timeout=4).raise_for_status()
            return True
        except requests.RequestException:
            return False

    def listar_modelos(self) -> list[str]:
        try:
            resp = requests.get(self.cfg.url_tags, timeout=8)
            resp.raise_for_status()
            return sorted(m["name"] for m in resp.json().get("models", []))
        except (requests.RequestException, ValueError, KeyError):
            return []

    def modelo_instalado(self, nombre: str | None = None) -> bool:
        nombre = nombre or self.modelo
        instalados = self.listar_modelos()
        # Ollama acepta "modelo" y "modelo:latest" indistintamente.
        return any(m == nombre or m.split(":")[0] == nombre.split(":")[0] and ":" not in nombre
                   for m in instalados)

    # ------------------------------------------------------------------ #
    # Generación
    # ------------------------------------------------------------------ #

    def _opciones(self, **extra) -> dict:
        opciones = {
            "temperature": self.cfg.temperatura,
            "num_predict": self.cfg.num_predict,
            "num_ctx": self.cfg.num_ctx,
        }
        opciones.update(extra)
        return opciones

    def _stream(self, url: str, payload: dict, mostrar: bool) -> Respuesta:
        try:
            resp = requests.post(
                url, json=payload, stream=True, timeout=self.cfg.timeout_llm
            )
            resp.raise_for_status()
        except requests.ConnectionError as e:
            raise OllamaNoDisponible(
                f"No se pudo conectar a {self.cfg.ollama_host}. "
                "Arranca el servidor con: ollama serve"
            ) from e

        texto: list[str] = []
        pensamiento: list[str] = []
        en_pensamiento = False
        ultimo_latido = 0.0

        for linea in resp.iter_lines():
            if not linea:
                continue
            try:
                data = json.loads(linea)
            except json.JSONDecodeError:
                continue

            if "error" in data:
                raise RuntimeError(f"Ollama: {data['error']}")

            # /api/chat anida en "message"; /api/generate va plano.
            bloque = data.get("message", data)
            fragmento_pensado = bloque.get("thinking") or ""
            fragmento = bloque.get("content") or bloque.get("response") or ""

            if fragmento_pensado:
                pensamiento.append(fragmento_pensado)
                if mostrar:
                    if not en_pensamiento:
                        # Los modelos de razonamiento pueden tardar minutos antes
                        # de emitir la primera palabra de la respuesta: se marca
                        # el arranque y se va latiendo para no parecer colgado.
                        print("\n[razonando]", end="", flush=True)
                        en_pensamiento = True
                        ultimo_latido = time.monotonic()
                    elif time.monotonic() - ultimo_latido > 3:
                        print(".", end="", flush=True)
                        ultimo_latido = time.monotonic()
            if fragmento:
                if en_pensamiento and mostrar:
                    print("\n", flush=True)
                    en_pensamiento = False
                texto.append(fragmento)
                if mostrar:
                    print(fragmento, end="", flush=True)

            if data.get("done"):
                break

        if mostrar:
            print()

        return Respuesta(
            texto="".join(texto).strip(),
            pensamiento="".join(pensamiento).strip(),
            modelo=self.modelo,
        )

    def generar(self, prompt: str, *, mostrar: bool = True, sistema: str = "") -> Respuesta:
        payload = {
            "model": self.modelo,
            "prompt": prompt,
            "stream": True,
            "options": self._opciones(),
        }
        if sistema:
            payload["system"] = sistema
        return self._stream(self.cfg.url_generate, payload, mostrar)

    def chatear(self, mensajes: list[dict], *, mostrar: bool = True) -> Respuesta:
        payload = {
            "model": self.modelo,
            "messages": mensajes,
            "stream": True,
            "options": self._opciones(temperature=max(self.cfg.temperatura, 0.4)),
        }
        return self._stream(self.cfg.url_chat, payload, mostrar)
