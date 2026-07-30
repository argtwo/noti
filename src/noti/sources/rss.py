"""Recopilación de noticias vía RSS.

Sustituye al scraping de HTML de la primera versión: los feeds RSS son un
contrato estable, se descargan en paralelo y traen fecha de publicación, así
que se puede filtrar por frescura en vez de confiar en el orden de la portada.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import feedparser
import requests

from ..config import USER_AGENT, Config, Feed
from ..modelos import Noticia

log = logging.getLogger(__name__)

# Palabras que elevan la prioridad de una noticia cuando hay que recortar.
_RELEVANTES = (
    "bitcoin", "btc", "ethereum", "eth", "solana", "sol", "cripto", "crypto",
    "oro", "gold", "xau", "petróleo", "petroleo", "oil", "crudo", "brent", "wti",
    "fed", "reserva federal", "bce", "ecb", "tipos", "tasas", "inflación",
    "inflacion", "cpi", "ipc", "empleo", "pib", "gdp", "recesión", "recesion",
    "dólar", "dolar", "dxy", "etf", "opep", "opec", "arancel", "tariff",
    "bono", "yield", "rendimiento", "banco central",
)


def _parsear_fecha(entrada) -> datetime | None:
    for campo in ("published_parsed", "updated_parsed"):
        valor = getattr(entrada, campo, None)
        if valor:
            try:
                return datetime(*valor[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue
    return None


def _limpiar(texto: str, limite: int = 320) -> str:
    import html
    import re

    texto = re.sub(r"<[^>]+>", " ", texto or "")
    texto = html.unescape(texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto[:limite]


def _descargar_feed(feed: Feed, cfg: Config) -> list[Noticia]:
    """Descarga y parsea un feed. Nunca lanza: devuelve [] ante cualquier fallo."""
    try:
        resp = requests.get(
            feed.url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml, */*"},
            timeout=cfg.timeout_http,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        log.warning("Feed %s no accesible: %s", feed.nombre, e)
        return []

    # feedparser tolera XML mal formado, cosa habitual en portales de prensa.
    parsed = feedparser.parse(resp.content)
    if not parsed.entries:
        log.warning("Feed %s no devolvió entradas", feed.nombre)
        return []

    noticias: list[Noticia] = []
    for entrada in parsed.entries[: cfg.max_por_feed]:
        titulo = _limpiar(getattr(entrada, "title", ""), 300)
        if len(titulo) < 15:
            continue
        noticias.append(
            Noticia(
                titulo=titulo,
                fuente=feed.nombre,
                categoria=feed.categoria,
                url=getattr(entrada, "link", "") or "",
                resumen=_limpiar(getattr(entrada, "summary", "")),
                publicado=_parsear_fecha(entrada),
            )
        )
    return noticias


def _puntuar(noticia: Noticia) -> tuple[int, float]:
    """Clave de orden: primero relevancia temática, luego recencia."""
    texto = f"{noticia.titulo} {noticia.resumen}".lower()
    relevante = any(p in texto for p in _RELEVANTES)
    if noticia.publicado is None:
        recencia = 0.0
    else:
        recencia = noticia.publicado.timestamp()
    return (1 if relevante else 0, recencia)


def recopilar(cfg: Config, feeds: tuple[Feed, ...] | None = None) -> list[Noticia]:
    """Descarga todos los feeds en paralelo y devuelve las noticias filtradas."""
    feeds = feeds or cfg.feeds
    recogidas: list[Noticia] = []

    with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
        futuros = {pool.submit(_descargar_feed, f, cfg): f for f in feeds}
        for futuro in as_completed(futuros):
            feed = futuros[futuro]
            try:
                items = futuro.result()
            except Exception as e:  # defensivo: un feed no debe tumbar el resto
                log.warning("Error procesando %s: %s", feed.nombre, e)
                continue
            print(f"  {feed.nombre:22} {len(items):3} noticias")
            recogidas.extend(items)

    # Descartar noticias rancias (las que no traen fecha se conservan).
    limite = datetime.now(timezone.utc) - timedelta(hours=cfg.horas_frescura)
    frescas = [n for n in recogidas if n.publicado is None or n.publicado >= limite]

    # Deduplicar por título normalizado.
    vistos: set[str] = set()
    unicas: list[Noticia] = []
    for n in sorted(frescas, key=_puntuar, reverse=True):
        clave = "".join(c for c in n.titulo.lower() if c.isalnum())[:70]
        if clave in vistos:
            continue
        vistos.add(clave)
        unicas.append(n)

    return unicas[: cfg.max_total]


def agrupar_por_categoria(noticias: list[Noticia]) -> dict[str, list[Noticia]]:
    grupos: dict[str, list[Noticia]] = {}
    for n in noticias:
        grupos.setdefault(n.categoria, []).append(n)
    return grupos
