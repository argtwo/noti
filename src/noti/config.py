"""Configuración central de Noti.

Prioridad de carga (de menor a mayor):
    1. Valores por defecto de este módulo
    2. `config.json` en la raíz del proyecto (si existe)
    3. Variables de entorno (`NOTI_*`), incluyendo las de un `.env` opcional
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

# --------------------------------------------------------------------------- #
# Rutas
# --------------------------------------------------------------------------- #

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
ANALISIS_DIR = DATA_DIR / "analisis"
CHATS_DIR = DATA_DIR / "chats"
VOCES_DIR = PROJECT_ROOT / "voces"


# --------------------------------------------------------------------------- #
# Perfiles de modelo
#
# Pensados para una GPU de 8 GB (RTX 3060 Ti) con 32-48 GB de RAM del sistema.
# Los modelos MoE ("a3b", gpt-oss) activan solo una fracción de sus pesos por
# token, así que siguen siendo usables cuando parte del modelo vive en RAM.
# --------------------------------------------------------------------------- #

PERFILES_MODELO: dict[str, str] = {
    # ~6.6 GB, entra entero en 8 GB de VRAM. El más rápido.
    "rapido": "qwen3.5:9b",
    # ~14 GB MXFP4, MoE 20B con ~3.6B parámetros activos, 128K de contexto.
    # Mejor equilibrio calidad/velocidad en hardware de consumo.
    "balanceado": "gpt-oss:20b",
    # ~24 GB, MoE 35B con 3B activos, 256K de contexto. Máxima calidad
    # alcanzable con offload a CPU; notablemente más lento.
    "profundo": "qwen3.6:35b-a3b",
}

MODELO_DEFAULT = PERFILES_MODELO["balanceado"]


# --------------------------------------------------------------------------- #
# Fuentes de noticias (RSS)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Feed:
    nombre: str
    url: str
    categoria: str  # "cripto" | "macro" | "españa"
    idioma: str = "es"


FEEDS_DEFAULT: tuple[Feed, ...] = (
    Feed("CoinTelegraph", "https://cointelegraph.com/rss", "cripto", "en"),
    Feed("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "cripto", "en"),
    Feed("Yahoo Finance ES", "https://es.finance.yahoo.com/rss/topstories", "macro"),
    Feed("Investing.com ES", "https://es.investing.com/rss/news.rss", "macro"),
    Feed("Expansión Mercados", "https://e00-expansion.uecdn.es/rss/mercados.xml", "españa"),
    Feed("Expansión Portada", "https://e00-expansion.uecdn.es/rss/portada.xml", "españa"),
    Feed(
        "Cinco Días",
        "https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/portada",
        "españa",
    ),
)


# --------------------------------------------------------------------------- #
# Activos seguidos
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Activo:
    codigo: str          # identificador corto usado en los prompts
    nombre: str          # nombre legible
    yahoo: str           # símbolo en la API de Yahoo Finance
    coingecko: str = ""  # id de CoinGecko (solo cripto), usado como respaldo


ACTIVOS_DEFAULT: tuple[Activo, ...] = (
    Activo("BTC", "Bitcoin", "BTC-USD", "bitcoin"),
    Activo("ETH", "Ethereum", "ETH-USD", "ethereum"),
    Activo("SOL", "Solana", "SOL-USD", "solana"),
    Activo("XAUUSD", "Oro (futuro)", "GC=F"),
    Activo("USOIL", "Petróleo WTI (futuro)", "CL=F"),
)

# Contexto de mercado que se adjunta al análisis aunque no se opere.
CONTEXTO_DEFAULT: tuple[Activo, ...] = (
    Activo("SPX", "S&P 500", "^GSPC"),
    Activo("DXY", "Índice dólar", "DX-Y.NYB"),
    Activo("VIX", "Volatilidad VIX", "^VIX"),
    Activo("EURUSD", "Euro/Dólar", "EURUSD=X"),
)


# --------------------------------------------------------------------------- #
# Configuración
# --------------------------------------------------------------------------- #

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


@dataclass
class Config:
    # Ollama
    ollama_host: str = "http://localhost:11434"
    modelo: str = MODELO_DEFAULT
    temperatura: float = 0.3
    num_ctx: int = 16384
    num_predict: int = 4096
    timeout_llm: int = 900

    # Recopilación de noticias
    horas_frescura: int = 36        # descarta noticias más antiguas
    max_por_feed: int = 20
    max_total: int = 90
    timeout_http: int = 15
    workers: int = 8

    # Precios
    incluir_precios: bool = True

    # Voz
    tts: str = "sapi"               # "sapi" | "piper" | "ninguno"
    voz_sapi: str = "Microsoft Sabina Desktop"
    modelo_piper: str = "es_ES-davefx-medium.onnx"
    velocidad_sapi: int = 3         # 1-5

    # Colecciones
    feeds: tuple[Feed, ...] = FEEDS_DEFAULT
    activos: tuple[Activo, ...] = ACTIVOS_DEFAULT
    contexto: tuple[Activo, ...] = CONTEXTO_DEFAULT

    # ---------------------------------------------------------------- #

    @property
    def url_generate(self) -> str:
        return f"{self.ollama_host.rstrip('/')}/api/generate"

    @property
    def url_chat(self) -> str:
        return f"{self.ollama_host.rstrip('/')}/api/chat"

    @property
    def url_tags(self) -> str:
        return f"{self.ollama_host.rstrip('/')}/api/tags"

    @property
    def ruta_piper(self) -> Path:
        return VOCES_DIR / self.modelo_piper

    def to_dict(self) -> dict:
        d = asdict(self)
        d["feeds"] = [asdict(f) for f in self.feeds]
        d["activos"] = [asdict(a) for a in self.activos]
        d["contexto"] = [asdict(a) for a in self.contexto]
        return d


_ENV_MAP = {
    "NOTI_OLLAMA_HOST": ("ollama_host", str),
    "NOTI_MODELO": ("modelo", str),
    "NOTI_TEMPERATURA": ("temperatura", float),
    "NOTI_NUM_CTX": ("num_ctx", int),
    "NOTI_NUM_PREDICT": ("num_predict", int),
    "NOTI_TIMEOUT_LLM": ("timeout_llm", int),
    "NOTI_HORAS_FRESCURA": ("horas_frescura", int),
    "NOTI_MAX_POR_FEED": ("max_por_feed", int),
    "NOTI_MAX_TOTAL": ("max_total", int),
    "NOTI_INCLUIR_PRECIOS": ("incluir_precios", lambda v: v.lower() not in ("0", "false", "no")),
    "NOTI_TTS": ("tts", str),
    "NOTI_VOZ_SAPI": ("voz_sapi", str),
    "NOTI_MODELO_PIPER": ("modelo_piper", str),
}


def _cargar_dotenv(ruta: Path) -> None:
    """Carga un .env sencillo sin dependencias externas."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def cargar_config(ruta_json: Path | None = None) -> Config:
    """Construye la configuración a partir de defaults + config.json + entorno."""
    _cargar_dotenv(PROJECT_ROOT / ".env")

    cfg = Config()

    ruta_json = ruta_json or (PROJECT_ROOT / "config.json")
    if ruta_json.exists():
        datos = json.loads(ruta_json.read_text(encoding="utf-8"))
        for clave, valor in datos.items():
            if clave == "feeds":
                cfg.feeds = tuple(Feed(**f) for f in valor)
            elif clave == "activos":
                cfg.activos = tuple(Activo(**a) for a in valor)
            elif clave == "contexto":
                cfg.contexto = tuple(Activo(**a) for a in valor)
            elif hasattr(cfg, clave):
                setattr(cfg, clave, valor)

    for env, (attr, conv) in _ENV_MAP.items():
        bruto = os.environ.get(env)
        if bruto:
            try:
                setattr(cfg, attr, conv(bruto))
            except (TypeError, ValueError):
                pass

    # El perfil también se puede indicar por nombre
    if cfg.modelo in PERFILES_MODELO:
        cfg.modelo = PERFILES_MODELO[cfg.modelo]

    for d in (ANALISIS_DIR, CHATS_DIR, VOCES_DIR):
        d.mkdir(parents=True, exist_ok=True)

    return cfg


def resolver_modelo(nombre: str | None, cfg: Config) -> str:
    """Traduce un alias de perfil a un tag real de Ollama."""
    if not nombre:
        return cfg.modelo
    return PERFILES_MODELO.get(nombre, nombre)
