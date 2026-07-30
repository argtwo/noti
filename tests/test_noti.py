"""Pruebas que no requieren red ni Ollama."""

from datetime import datetime, timedelta, timezone

import pytest

from noti.config import PERFILES_MODELO, Config, cargar_config, resolver_modelo
from noti.modelos import Cotizacion, Noticia
from noti.prompts import prompt_analisis, prompt_sistema_chat
from noti.sources.rss import _puntuar, agrupar_por_categoria
from noti.tts import limpiar_para_voz


def _noticia(titulo="Bitcoin sube con fuerza tras el dato de inflación",
             fuente="CoinTelegraph", categoria="cripto", horas=1):
    return Noticia(
        titulo=titulo,
        fuente=fuente,
        categoria=categoria,
        publicado=datetime.now(timezone.utc) - timedelta(hours=horas),
    )


# --------------------------------------------------------------------- config


def test_perfiles_resuelven_a_tags():
    cfg = Config()
    assert resolver_modelo("rapido", cfg) == PERFILES_MODELO["rapido"]
    assert resolver_modelo("gpt-oss:20b", cfg) == "gpt-oss:20b"
    assert resolver_modelo(None, cfg) == cfg.modelo


def test_urls_ollama_sin_barra_doble():
    cfg = Config(ollama_host="http://localhost:11434/")
    assert cfg.url_chat == "http://localhost:11434/api/chat"
    assert cfg.url_generate == "http://localhost:11434/api/generate"


def test_cargar_config_crea_directorios(tmp_path):
    cfg = cargar_config(tmp_path / "no-existe.json")
    assert isinstance(cfg, Config)
    assert cfg.horas_frescura > 0


# -------------------------------------------------------------------- modelos


def test_linea_noticia_incluye_fuente():
    linea = _noticia().linea()
    assert "CoinTelegraph" in linea
    assert "Bitcoin" in linea


@pytest.mark.parametrize(
    "precio,esperado",
    [(64791.0, "64,791"), (83.99, "83.99"), (0.4512, "0.4512")],
)
def test_formato_precio(precio, esperado):
    assert esperado in Cotizacion("X", "X", precio, 1.5).linea()


def test_cotizacion_sin_cambio():
    assert "n/d" in Cotizacion("X", "X", 10.0, None).linea()


# ------------------------------------------------------------------------ rss


def test_noticia_relevante_puntua_mas():
    relevante = _noticia("La Fed recorta tipos y el oro se dispara")
    irrelevante = _noticia("Una startup de moda abre tienda en Milán")
    assert _puntuar(relevante) > _puntuar(irrelevante)


def test_agrupar_por_categoria():
    grupos = agrupar_por_categoria([
        _noticia(categoria="cripto"),
        _noticia("El BCE mantiene los tipos", categoria="macro"),
    ])
    assert set(grupos) == {"cripto", "macro"}
    assert len(grupos["cripto"]) == 1


# -------------------------------------------------------------------- prompts


def test_prompt_analisis_incluye_activos_y_datos():
    cfg = Config()
    prompt = prompt_analisis(
        [_noticia()],
        [Cotizacion("BTC", "Bitcoin", 64791.0, 1.6)],
        [Cotizacion("SPX", "S&P 500", 7421.7, 0.2)],
        cfg,
    )
    for activo in cfg.activos:
        assert activo.codigo in prompt
    assert "64,791" in prompt
    assert "Bitcoin sube" in prompt


def test_prompt_analisis_sin_noticias_no_revienta():
    prompt = prompt_analisis([], [], [], Config())
    assert "No se pudo recopilar" in prompt


def test_prompt_sistema_chat_lleva_el_contexto():
    prompt = prompt_sistema_chat("INFORME DE PRUEBA", Config())
    assert "INFORME DE PRUEBA" in prompt
    assert "BTC" in prompt


# ------------------------------------------------------------------------ tts


def test_limpiar_para_voz_quita_markdown():
    crudo = (
        "## Resumen\n"
        "- **BTC** sube un `3%`\n"
        "- Ver https://ejemplo.com y [esto](https://otro.com)\n"
        "```\ncodigo()\n```\n"
        "> disclaimer\n"
    )
    limpio = limpiar_para_voz(crudo)
    for simbolo in ("##", "**", "`", "http", "["):
        assert simbolo not in limpio
    assert "BTC sube un 3%" in limpio
    assert "esto" in limpio


def test_limpiar_para_voz_vacio():
    assert limpiar_para_voz("```\nsolo codigo\n```") == ""
