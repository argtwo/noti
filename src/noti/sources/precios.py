"""Cotizaciones en tiempo casi real.

Fuente principal: endpoint público de gráficos de Yahoo Finance, que cubre
cripto, futuros, índices y divisas con el mismo formato.
Respaldo para cripto: CoinGecko (API pública sin clave).
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from ..config import USER_AGENT, Activo, Config
from ..modelos import Cotizacion

log = logging.getLogger(__name__)

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
COINGECKO = "https://api.coingecko.com/api/v3/simple/price"


def _yahoo(activo: Activo, cfg: Config) -> Cotizacion | None:
    try:
        resp = requests.get(
            YAHOO_CHART.format(simbolo=activo.yahoo),
            params={"range": "5d", "interval": "1d"},
            headers={"User-Agent": USER_AGENT},
            timeout=cfg.timeout_http,
        )
        resp.raise_for_status()
        meta = resp.json()["chart"]["result"][0]["meta"]
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        log.debug("Yahoo falló para %s: %s", activo.codigo, e)
        return None

    precio = meta.get("regularMarketPrice")
    previo = meta.get("previousClose") or meta.get("chartPreviousClose")
    if precio is None:
        return None

    cambio = None
    if previo:
        cambio = (precio - previo) / previo * 100

    return Cotizacion(
        codigo=activo.codigo,
        nombre=activo.nombre,
        precio=float(precio),
        cambio_pct=cambio,
        moneda=meta.get("currency", "USD"),
        origen="yahoo",
    )


def _coingecko(activos: list[Activo], cfg: Config) -> dict[str, Cotizacion]:
    ids = [a.coingecko for a in activos if a.coingecko]
    if not ids:
        return {}
    try:
        resp = requests.get(
            COINGECKO,
            params={
                "ids": ",".join(ids),
                "vs_currencies": "usd",
                "include_24hr_change": "true",
            },
            headers={"User-Agent": USER_AGENT},
            timeout=cfg.timeout_http,
        )
        resp.raise_for_status()
        datos = resp.json()
    except (requests.RequestException, ValueError) as e:
        log.debug("CoinGecko falló: %s", e)
        return {}

    salida: dict[str, Cotizacion] = {}
    for activo in activos:
        entrada = datos.get(activo.coingecko)
        if not entrada or "usd" not in entrada:
            continue
        salida[activo.codigo] = Cotizacion(
            codigo=activo.codigo,
            nombre=activo.nombre,
            precio=float(entrada["usd"]),
            cambio_pct=entrada.get("usd_24h_change"),
            origen="coingecko",
        )
    return salida


def obtener(activos: tuple[Activo, ...], cfg: Config) -> list[Cotizacion]:
    """Devuelve las cotizaciones disponibles, sin fallar si alguna falta."""
    resultados: dict[str, Cotizacion] = {}

    with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
        futuros = {pool.submit(_yahoo, a, cfg): a for a in activos}
        for futuro in as_completed(futuros):
            cot = futuro.result()
            if cot:
                resultados[cot.codigo] = cot

    faltantes = [a for a in activos if a.codigo not in resultados and a.coingecko]
    if faltantes:
        resultados.update(_coingecko(faltantes, cfg))

    # Conservar el orden declarado en la configuración.
    return [resultados[a.codigo] for a in activos if a.codigo in resultados]
