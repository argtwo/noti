"""Construcción de los prompts de análisis y de chat."""

from __future__ import annotations

from datetime import datetime

from .config import Config
from .modelos import Cotizacion, Noticia
from .sources.rss import agrupar_por_categoria

ETIQUETAS = {
    "cripto": "CRIPTOMONEDAS",
    "macro": "MACRO / MERCADOS GLOBALES",
    "españa": "ESPAÑA / EUROPA",
}

DESCARGO = (
    "Este material es un ejercicio de análisis generado automáticamente y no "
    "constituye asesoramiento financiero ni recomendación de inversión."
)


def _bloque_noticias(noticias: list[Noticia]) -> str:
    if not noticias:
        return "(No se pudo recopilar ninguna noticia en esta ejecución.)"

    partes: list[str] = []
    for categoria, items in agrupar_por_categoria(noticias).items():
        titulo = ETIQUETAS.get(categoria, categoria.upper())
        cuerpo = "\n".join(n.linea() for n in items)
        partes.append(f"### {titulo} ({len(items)})\n{cuerpo}")
    return "\n\n".join(partes)


def _bloque_precios(cotizaciones: list[Cotizacion], contexto: list[Cotizacion]) -> str:
    if not cotizaciones and not contexto:
        return ""
    partes = ["## DATOS DE MERCADO (spot, en el momento de la ejecución)"]
    if cotizaciones:
        partes.append("### Activos seguidos\n" + "\n".join(c.linea() for c in cotizaciones))
    if contexto:
        partes.append("### Contexto general\n" + "\n".join(c.linea() for c in contexto))
    return "\n\n".join(partes)


def prompt_analisis(
    noticias: list[Noticia],
    cotizaciones: list[Cotizacion],
    contexto: list[Cotizacion],
    cfg: Config,
) -> str:
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
    lista_activos = "\n".join(f"   - **{a.codigo}** — {a.nombre}" for a in cfg.activos)

    return f"""Eres un analista de mercados con experiencia en cripto, materias primas y macro.
Fecha y hora de referencia: {ahora}.

Trabaja EXCLUSIVAMENTE con la información de abajo. Si un dato no aparece, dilo
en lugar de inventarlo. No cites precios que no estén en la sección de datos de
mercado.

{_bloque_precios(cotizaciones, contexto)}

## TITULARES RECOPILADOS

{_bloque_noticias(noticias)}

---

# TAREA

Redacta el informe en español y en Markdown, con esta estructura exacta:

## 1. Resumen del día
De 3 a 5 puntos con lo verdaderamente relevante. Cada punto debe apoyarse en un
titular concreto de la lista.

## 2. Análisis por activo
Una subsección por cada uno de estos activos:
{lista_activos}

En cada uno incluye:
- **Sentimiento**: alcista / bajista / neutral, y por qué (referencia al titular o dato).
- **Lectura del precio**: qué dice la variación de 24h del bloque de datos de mercado.
- **Catalizadores**: qué podría moverlo en los próximos días.
- **Sesgo operativo**: comprar / vender / esperar, con el razonamiento en una frase.
- **Confianza**: alta / media / baja, según cuánta evidencia haya en las fuentes.

Si no hay noticias específicas de un activo, dilo explícitamente y razona por
correlación (por ejemplo, SOL respecto a BTC) marcando confianza baja.

## 3. Calendario y movimientos esperados
Eventos macro, decisiones de bancos centrales, vencimientos o publicaciones de
datos que se deduzcan de los titulares, con la fecha si aparece.

## 4. Top 3 oportunidades
Tabla con: Activo | Dirección (largo/corto) | Horizonte | Razón | Invalidación
(qué tendría que pasar para descartar la idea).

## 5. Riesgos y puntos ciegos
Qué NO sabemos con estas fuentes y qué podría invalidar todo el análisis.

---
Sé concreto y cuantitativo cuando los datos lo permitan. Evita relleno y
disclaimers largos: al final añade únicamente esta línea:

> {DESCARGO}"""


def prompt_sistema_chat(analisis_texto: str, cfg: Config) -> str:
    activos = ", ".join(a.codigo for a in cfg.activos)
    return f"""Eres un analista de mercados que conversa sobre informes ya generados.

Dispones de los siguientes análisis recientes como contexto:

{analisis_texto}

INSTRUCCIONES:
- Responde siempre en español, de forma directa y concreta.
- Apóyate en los análisis anteriores; cita de qué informe y fecha sale cada dato.
- Activos cubiertos: {activos}.
- Distingue con claridad entre lo que está en los informes y lo que es
  interpretación tuya; marca esto último como especulación.
- Si te preguntan por algo que no está en el contexto, dilo en vez de inventarlo.
- No repitas descargos legales en cada respuesta.
- Respuestas breves salvo que se te pida desarrollo."""
