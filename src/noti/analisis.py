"""Pipeline de generación del informe diario."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from .almacen import guardar_analisis
from .config import Config
from .llm.ollama import ClienteOllama, OllamaNoDisponible
from .modelos import Cotizacion
from .prompts import prompt_analisis
from .sources import precios, rss


def _cabecera(cfg: Config, modelo: str) -> None:
    activos = ", ".join(a.codigo for a in cfg.activos)
    print()
    print("=" * 66)
    print("  NOTI — análisis de noticias financieras")
    print(f"  Modelo  : {modelo}")
    print(f"  Activos : {activos}")
    print(f"  Fuentes : {len(cfg.feeds)} feeds RSS")
    print("=" * 66)
    print()


def ejecutar(cfg: Config, modelo: str | None = None, mostrar: bool = True) -> Path | None:
    cliente = ClienteOllama(cfg, modelo)
    _cabecera(cfg, cliente.modelo)

    if not cliente.disponible():
        print(f"[ERROR] Ollama no responde en {cfg.ollama_host}.")
        print("        Arráncalo con: ollama serve")
        return None

    instalados = cliente.listar_modelos()
    if instalados and cliente.modelo not in instalados:
        print(f"[AVISO] El modelo '{cliente.modelo}' no aparece instalado.")
        print(f"        Descárgalo con: ollama pull {cliente.modelo}")
        print(f"        Disponibles: {', '.join(instalados)}")
        return None

    print("[1/4] Recopilando titulares...")
    inicio = time.monotonic()
    noticias = rss.recopilar(cfg)
    print(f"      {len(noticias)} titulares únicos y recientes "
          f"({time.monotonic() - inicio:.1f}s)")

    cotizaciones: list[Cotizacion] = []
    contexto: list[Cotizacion] = []
    if cfg.incluir_precios:
        print("\n[2/4] Consultando cotizaciones...")
        cotizaciones = precios.obtener(cfg.activos, cfg)
        contexto = precios.obtener(cfg.contexto, cfg)
        for c in [*cotizaciones, *contexto]:
            print(f"      {c.linea()[2:]}")
    else:
        print("\n[2/4] Cotizaciones desactivadas.")

    if not noticias and not cotizaciones:
        print("\n[ERROR] Sin noticias ni precios: nada que analizar.")
        print("        Revisa tu conexión o los feeds configurados.")
        return None

    print("\n[3/4] Construyendo el prompt...")
    prompt = prompt_analisis(noticias, cotizaciones, contexto, cfg)
    print(f"      ~{len(prompt) // 4} tokens de entrada")

    print(f"\n[4/4] Consultando a {cliente.modelo}...\n")
    print("-" * 66)
    try:
        respuesta = cliente.generar(prompt, mostrar=mostrar)
    except OllamaNoDisponible as e:
        print(f"\n[ERROR] {e}")
        return None
    except RuntimeError as e:
        print(f"\n[ERROR] {e}")
        return None
    print("-" * 66)

    if not respuesta.texto:
        print("\n[ERROR] El modelo no devolvió contenido.")
        return None

    ruta = guardar_analisis(
        respuesta.texto, cliente.modelo, noticias, cotizaciones, contexto
    )
    print(f"\nGuardado en: {ruta}")
    return ruta


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["analizar", *(argv or sys.argv[1:])])
