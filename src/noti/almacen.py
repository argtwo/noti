"""Persistencia de análisis y conversaciones en `data/`."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .config import ANALISIS_DIR, CHATS_DIR
from .modelos import Analisis, Cotizacion, Noticia

_PATRON = re.compile(r"analisis_(\d{8}_\d{4})")


def guardar_analisis(
    texto: str,
    modelo: str,
    noticias: list[Noticia],
    cotizaciones: list[Cotizacion],
    contexto: list[Cotizacion],
) -> Path:
    ahora = datetime.now()
    ruta = ANALISIS_DIR / f"analisis_{ahora:%Y%m%d_%H%M}.md"

    partes = [
        "# NOTI — Análisis de mercado",
        "",
        f"- **Fecha**: {ahora:%Y-%m-%d %H:%M}",
        f"- **Modelo**: {modelo}",
        f"- **Titulares analizados**: {len(noticias)}",
        "",
        "---",
        "",
        texto,
        "",
        "---",
        "",
        "## Anexo — datos de entrada",
        "",
    ]

    if cotizaciones or contexto:
        partes.append("### Cotizaciones")
        partes += [c.linea() for c in [*cotizaciones, *contexto]]
        partes.append("")

    if noticias:
        partes.append("### Titulares")
        for n in noticias:
            enlace = f" — {n.url}" if n.url else ""
            partes.append(f"{n.linea()}{enlace}")

    ruta.write_text("\n".join(partes), encoding="utf-8")
    return ruta


def _fecha_desde_nombre(ruta: Path) -> str:
    m = _PATRON.search(ruta.stem)
    if not m:
        return ruta.stem
    try:
        return datetime.strptime(m.group(1), "%Y%m%d_%H%M").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return ruta.stem


def cargar_ultimos(n: int = 2) -> list[Analisis]:
    """Devuelve los `n` análisis más recientes (.md y .txt heredados)."""
    archivos = [
        p for patron in ("analisis_*.md", "analisis_*.txt")
        for p in ANALISIS_DIR.glob(patron)
    ]
    archivos.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    salida: list[Analisis] = []
    for ruta in archivos[:n]:
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except OSError:
            continue
        salida.append(
            Analisis(
                fecha=datetime.fromtimestamp(ruta.stat().st_mtime),
                modelo="",
                texto=contenido,
                ruta=str(ruta),
            )
        )
    return salida


def etiqueta(analisis: Analisis) -> str:
    return _fecha_desde_nombre(Path(analisis.ruta))


def exportar_chat(historial: list[dict], modelo: str) -> Path:
    ahora = datetime.now()
    ruta = CHATS_DIR / f"chat_{ahora:%Y%m%d_%H%M}.md"
    partes = [
        "# NOTI Chat — exportación",
        "",
        f"- **Fecha**: {ahora:%Y-%m-%d %H:%M}",
        f"- **Modelo**: {modelo}",
        "",
        "---",
        "",
    ]
    for mensaje in historial:
        rol = "Tú" if mensaje["role"] == "user" else "Noti"
        partes += [f"### {rol}", "", mensaje["content"], ""]
    ruta.write_text("\n".join(partes), encoding="utf-8")
    return ruta
