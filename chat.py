#!/usr/bin/env python3
"""Atajo de compatibilidad: `python chat.py` == `noti chat`.

El código real vive en `src/noti/`. Instala el paquete con `pip install -e .`
para disponer del comando `noti` en el PATH.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from noti.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["chat", *sys.argv[1:]]))
