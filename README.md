# Noti

Recopila noticias financieras de varios feeds RSS, las cruza con cotizaciones en
tiempo casi real y genera un informe de mercado usando un **LLM que corre en tu
propia máquina** vía [Ollama](https://ollama.com). Después puedes conversar con
ese informe desde la terminal, con voz opcional.

Nada sale de tu equipo salvo las peticiones a los feeds públicos y a las APIs de
precios. No hay claves de API, ni cuentas, ni coste por token.

**Activos cubiertos por defecto:** BTC, ETH, SOL, XAUUSD (oro), USOIL (WTI),
con S&P 500, DXY, VIX y EUR/USD como contexto.

> ⚠️ Proyecto personal de análisis automatizado. **No es asesoramiento
> financiero.** Un LLM puede equivocarse, alucinar datos y malinterpretar
> titulares. No operes con dinero real basándote en su salida.

---

## Índice

- [Instalación](#instalación)
- [Uso](#uso)
- [Elegir modelo](#elegir-modelo)
- [Voz](#voz)
- [Comandos del chat](#comandos-del-chat)
- [Configuración](#configuración)
- [Estructura](#estructura)
- [Cómo funciona](#cómo-funciona)
- [Problemas frecuentes](#problemas-frecuentes)
- [Licencia](#licencia)

---

## Instalación

### 1. Ollama

```bash
# https://ollama.com/download
ollama serve            # deja el servidor corriendo
ollama pull gpt-oss:20b # modelo por defecto (~13 GB)
```

### 2. Noti

```bash
git clone https://github.com/argtwo/noti.git
cd noti
pip install -e .
```

Extras opcionales:

```bash
pip install -e ".[voz]"      # voz neuronal Piper
pip install -e ".[windows]"  # voz SAPI de Windows
pip install -e ".[dev]"      # pytest + ruff
```

### 3. Comprobar

```bash
noti modelos    # lista los modelos que ve en Ollama
noti precios    # cotizaciones actuales, sin usar el LLM
```

---

## Uso

```bash
noti analizar          # informe del día -> data/analisis/analisis_AAAAMMDD_HHMM.md
noti chat              # conversación sobre los últimos informes
```

Si prefieres no instalar el paquete, los atajos siguen funcionando:

```bash
python noti.py
python chat.py
```

### Todos los subcomandos

| Comando | Qué hace |
|---|---|
| `noti analizar` | Recopila, consulta precios y genera el informe |
| `noti chat` | Chat sobre los informes ya generados |
| `noti precios` | Solo cotizaciones, sin LLM |
| `noti noticias` | Solo titulares recopilados, sin LLM |
| `noti modelos` | Modelos instalados en Ollama y perfiles configurados |

### Opciones útiles

```bash
noti analizar --modelo rapido     # perfil más ligero
noti analizar --horas 12          # solo titulares de las últimas 12 h
noti analizar --sin-precios       # omite la consulta de cotizaciones
noti chat --voz piper             # chat leído en voz alta
noti chat --contexto 3            # carga los 3 informes más recientes
noti -v analizar                  # log detallado (útil si un feed falla)
```

---

## Elegir modelo

Hay tres perfiles preconfigurados; puedes usar el alias en vez del tag completo.

| Perfil | Modelo | Tamaño | Cuándo usarlo |
|---|---|---|---|
| `rapido` | `qwen3.5:9b` | ~6,6 GB | Entra entero en 8 GB de VRAM. El más rápido. |
| `balanceado` | `gpt-oss:20b` | ~13 GB | **Por defecto.** MoE de 20B con ~3,6B activos y 128K de contexto: mucho mejor razonamiento y sigue siendo usable con offload a CPU. |
| `profundo` | `qwen3.6:35b-a3b` | ~24 GB | MoE de 35B / 3B activos, 256K de contexto. La mejor calidad que mueve una GPU de consumo, a costa de velocidad. |

```bash
noti analizar --modelo rapido
noti analizar --modelo profundo
noti analizar --modelo mixtral:8x7b   # o cualquier tag de Ollama
```

**Regla práctica de memoria:** a cuantización Q4 cuenta ~0,6 GB por cada mil
millones de parámetros, más un 20-30 % para el contexto. Los modelos MoE
(`gpt-oss`, los `-a3b`) solo activan una fracción de sus pesos por token, así que
aguantan bien cuando parte del modelo vive en RAM en lugar de en la VRAM.

Referencia de hardware: con una **RTX 3060 Ti (8 GB) + 48 GB de RAM**,
`gpt-oss:20b` tarda del orden de minutos en un informe completo. `rapido` es
sensiblemente más ágil si solo quieres un vistazo.

---

## Voz

Dos motores, ambos **offline**:

| Motor | Calidad | Notas |
|---|---|---|
| `sapi` | Básica | Voces de Windows. Instantánea, sin descargas. Requiere `pywin32`. |
| `piper` | Neuronal | Mucho mejor. Requiere `pip install -e ".[voz]"` y descargar el modelo. |

```bash
python scripts/descargar_voz.py --listar    # ver voces disponibles
python scripts/descargar_voz.py             # descarga es_ES-davefx-medium
noti chat --voz piper
```

Dentro del chat puedes cambiar en caliente con `voz piper`, `voz sapi` o `voz`
para apagarla.

---

## Comandos del chat

**Conversación**

| Comando | Acción |
|---|---|
| `limpiar` / `clear` | Reinicia el historial; el contexto de los informes se mantiene |
| `historial` | Turnos acumulados |
| `exportar` | Guarda la conversación en `data/chats/` |

**Informes**

| Comando | Acción |
|---|---|
| `analisis` | Muestra los informes cargados |
| `contexto <n>` | Recarga los `n` informes más recientes (1-5) |
| `nuevo` | Genera un informe nuevo y lo recarga sin salir del chat |

**Modelo y voz**

| Comando | Acción |
|---|---|
| `modelo` | Lista modelos instalados y perfiles |
| `modelo <nombre>` | Cambia de modelo (acepta perfiles) |
| `voz` | Activa o desactiva la lectura |
| `voz sapi` / `voz piper` | Cambia de motor |
| `velocidad <1-5>` | Velocidad de la voz SAPI |

`ayuda` muestra todo esto dentro del programa; `salir` termina.

---

## Configuración

Todo tiene valores por defecto razonables. Para cambiarlos, en orden de
prioridad creciente:

1. Defaults de `src/noti/config.py`
2. Un `config.json` en la raíz
3. Variables de entorno `NOTI_*` (o un archivo `.env`)

```bash
cp .env.example .env
```

Variables más habituales:

| Variable | Por defecto | Descripción |
|---|---|---|
| `NOTI_MODELO` | `gpt-oss:20b` | Tag de Ollama o perfil |
| `NOTI_OLLAMA_HOST` | `http://localhost:11434` | Útil si Ollama corre en otra máquina |
| `NOTI_HORAS_FRESCURA` | `36` | Antigüedad máxima de un titular |
| `NOTI_MAX_TOTAL` | `90` | Titulares máximos que llegan al prompt |
| `NOTI_TEMPERATURA` | `0.3` | Más bajo = más conservador |
| `NOTI_INCLUIR_PRECIOS` | `true` | Desactiva la consulta de cotizaciones |

Para cambiar **feeds o activos**, crea un `config.json`:

```json
{
  "modelo": "profundo",
  "horas_frescura": 24,
  "activos": [
    {"codigo": "BTC", "nombre": "Bitcoin", "yahoo": "BTC-USD", "coingecko": "bitcoin"},
    {"codigo": "NVDA", "nombre": "Nvidia", "yahoo": "NVDA"}
  ],
  "feeds": [
    {"nombre": "CoinTelegraph", "url": "https://cointelegraph.com/rss", "categoria": "cripto", "idioma": "en"}
  ]
}
```

`config.json` y `.env` están en `.gitignore`: son tuyos y no se suben.

---

## Estructura

```
noti/
├── src/noti/
│   ├── cli.py            # subcomandos y argumentos
│   ├── config.py         # defaults, perfiles, feeds, activos
│   ├── modelos.py        # Noticia, Cotizacion, Analisis
│   ├── prompts.py        # plantillas de análisis y de chat
│   ├── analisis.py       # pipeline del informe
│   ├── chat.py           # REPL conversacional
│   ├── almacen.py        # guardado y carga en data/
│   ├── sources/
│   │   ├── rss.py        # descarga paralela de feeds, dedupe, filtro
│   │   └── precios.py    # Yahoo Finance + CoinGecko de respaldo
│   ├── llm/ollama.py     # cliente de Ollama con streaming
│   └── tts/              # motores de voz (sapi, piper)
├── scripts/descargar_voz.py
├── tests/
├── data/                 # informes y chats generados (no se versiona)
├── voces/                # modelos Piper (no se versiona)
├── noti.py               # atajo -> noti analizar
└── chat.py               # atajo -> noti chat
```

---

## Cómo funciona

1. **Recopilar.** Siete feeds RSS (CoinTelegraph, CoinDesk, Yahoo Finance ES,
   Investing.com ES, Expansión ×2, Cinco Días) se descargan en paralelo. Se
   descartan los titulares de más de 36 h, se deduplica por título normalizado y
   se prioriza por relevancia temática (menciones a Fed, BCE, inflación, cripto,
   crudo, oro…) antes de recortar a 90.
2. **Cotizar.** Yahoo Finance da precio y variación de 24 h para cripto,
   futuros, índices y divisas con el mismo endpoint; CoinGecko cubre la cripto si
   Yahoo falla.
3. **Analizar.** Se construye un prompt con precios primero y titulares
   agrupados por categoría, y se pide un informe con estructura fija: resumen,
   análisis por activo (con nivel de confianza), calendario, top 3 de
   oportunidades con condición de invalidación, y riesgos.
4. **Guardar.** El informe se escribe en `data/analisis/` como Markdown, con un
   anexo que incluye los titulares y precios exactos que se usaron — así se puede
   auditar de dónde salió cada afirmación.
5. **Conversar.** `noti chat` carga los últimos informes como contexto de sistema
   y mantiene el historial multi-turno contra `/api/chat`.

### Sobre la versión anterior

La v1 raspaba HTML de CoinTelegraph y Yahoo con selectores CSS, que se rompen
cada vez que esos sitios cambian el marcado. La v2 usa RSS (contrato estable,
con fecha de publicación), añade precios reales para que el modelo no tenga que
adivinarlos, separa la lógica en módulos testeables y hace que ningún fallo de
una fuente tumbe la ejecución completa.

---

## Problemas frecuentes

**`Ollama no responde`** — arranca el servidor con `ollama serve` y comprueba
con `curl http://localhost:11434/api/tags`.

**`El modelo no aparece instalado`** — `ollama pull gpt-oss:20b`, o usa
`--modelo` con algo que sí tengas (`noti modelos` te lo dice).

**Va muy lento** — el modelo no cabe en la VRAM y está tirando de CPU. Prueba
`--modelo rapido`, o baja `NOTI_NUM_CTX` a `8192`.

**Un feed devuelve 0 noticias** — algunos portales bloquean por User-Agent o
cambian de URL. Ejecuta `noti -v noticias` para ver el error concreto; el resto
de fuentes sigue funcionando igualmente.

**La voz Piper no arranca** — necesitas `pip install -e ".[voz]"` y haber
ejecutado `python scripts/descargar_voz.py`.

**Los precios salen a `n/d`** — Yahoo limita por volumen de peticiones de forma
esporádica. Reintenta, o usa `--sin-precios`.

---

## Desarrollo

```bash
pip install -e ".[dev]"
pytest          # pruebas sin red ni Ollama
ruff check src  # linter
```

---

## Licencia

MIT — ver [LICENSE](LICENSE).

Las noticias pertenecen a sus respectivos medios; Noti solo consume sus feeds
RSS públicos y trabaja con los titulares. Los precios provienen de las APIs
públicas de Yahoo Finance y CoinGecko, sujetas a sus propias condiciones de uso.

---

## Autor

**Fabrizio Bertolo** â€” [LinkedIn](https://www.linkedin.com/in/fabriziobertolo/) Â· [GitHub](https://github.com/argtwo)

Tecnico de soporte IT con 20 anos de experiencia (Help Desk N1/N2, PostgreSQL, ERP).
Construyo herramientas propias para automatizar trabajo real: pipelines de datos,
integracion de LLMs y aplicaciones local-first.

Si reutilizas este proyecto o tienes dudas sobre como esta montado, escribeme.
