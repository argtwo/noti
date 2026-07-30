#!/usr/bin/env python3
"""Descarga un modelo de voz Piper en español a `voces/`.

Uso:
    python scripts/descargar_voz.py                 # voz por defecto (davefx)
    python scripts/descargar_voz.py --voz sharvard  # otra voz
    python scripts/descargar_voz.py --listar
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
VOCES_DIR = RAIZ / "voces"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"

VOCES = {
    "davefx":   ("es/es_ES/davefx/medium",   "es_ES-davefx-medium",   "Masculina, España, equilibrada"),
    "sharvard": ("es/es_ES/sharvard/medium", "es_ES-sharvard-medium", "Femenina, España, muy clara"),
    "carlfm":   ("es/es_ES/carlfm/x_low",    "es_ES-carlfm-x_low",    "Masculina, España, ligera y rápida"),
    "claude":   ("es/es_MX/claude/high",     "es_MX-claude-high",     "Femenina, México, alta calidad"),
}


def descargar(url: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        hecho = 0
        with open(destino, "wb") as f:
            for trozo in r.iter_content(chunk_size=1 << 16):
                f.write(trozo)
                hecho += len(trozo)
                if total:
                    pct = hecho * 100 // total
                    print(f"\r  {destino.name}: {pct:3}%  ({hecho / 1e6:.1f} MB)",
                          end="", flush=True)
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--voz", default="davefx", choices=list(VOCES))
    parser.add_argument("--listar", action="store_true", help="Muestra las voces disponibles")
    args = parser.parse_args()

    if args.listar:
        print("\nVoces disponibles:\n")
        for clave, (_, archivo, desc) in VOCES.items():
            print(f"  {clave:10} {archivo:24} {desc}")
        print()
        return 0

    ruta_hf, archivo, desc = VOCES[args.voz]
    print(f"\nDescargando '{args.voz}' — {desc}\n")

    for sufijo in (".onnx", ".onnx.json"):
        destino = VOCES_DIR / f"{archivo}{sufijo}"
        if destino.exists():
            print(f"  {destino.name}: ya existe, se omite")
            continue
        try:
            descargar(f"{BASE}/{ruta_hf}/{archivo}{sufijo}", destino)
        except requests.RequestException as e:
            print(f"\n[ERROR] No se pudo descargar {archivo}{sufijo}: {e}")
            return 1

    print(f"\nListo. Actívala con:  NOTI_MODELO_PIPER={archivo}.onnx")
    print("O en el chat:          noti chat --voz piper\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
