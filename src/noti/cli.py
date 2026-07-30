"""Punto de entrada de la línea de comandos."""

from __future__ import annotations

import argparse
import logging
import sys

from .config import PERFILES_MODELO, cargar_config, resolver_modelo

DESCRIPCION = """\
Noti — recopila noticias financieras y las analiza con un LLM local (Ollama).

Ejemplos:
  noti analizar                        Informe del día con el modelo por defecto
  noti analizar --modelo rapido        Usa el perfil rápido (qwen3.5:9b)
  noti chat                            Conversa sobre los últimos análisis
  noti chat --voz piper                Chat con voz neuronal
  noti precios                         Solo cotizaciones, sin LLM
  noti modelos                         Modelos disponibles en Ollama
"""


def _construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="noti",
        description=DESCRIPCION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--verboso", action="store_true", help="Registro detallado")
    sub = parser.add_subparsers(dest="comando")

    perfiles = ", ".join(PERFILES_MODELO)

    p_an = sub.add_parser("analizar", help="Genera el informe del día")
    p_an.add_argument("--modelo", metavar="NOMBRE",
                      help=f"Tag de Ollama o perfil ({perfiles})")
    p_an.add_argument("--sin-precios", action="store_true",
                      help="Omite la consulta de cotizaciones")
    p_an.add_argument("--horas", type=int, metavar="N",
                      help="Antigüedad máxima de los titulares (por defecto 36)")

    p_ch = sub.add_parser("chat", help="Conversa sobre los análisis guardados")
    p_ch.add_argument("--modelo", metavar="NOMBRE",
                      help=f"Tag de Ollama o perfil ({perfiles})")
    p_ch.add_argument("--voz", choices=["sapi", "piper", "ninguno"], default="ninguno",
                      help="Motor de voz (por defecto: ninguno)")
    p_ch.add_argument("--contexto", type=int, default=2, metavar="N",
                      help="Cuántos análisis cargar como contexto (por defecto 2)")

    sub.add_parser("precios", help="Muestra las cotizaciones actuales")
    sub.add_parser("noticias", help="Muestra los titulares recopilados, sin LLM")
    sub.add_parser("modelos", help="Lista los modelos instalados en Ollama")

    return parser


def _cmd_precios(cfg) -> int:
    from .sources import precios

    print("\nActivos seguidos")
    for c in precios.obtener(cfg.activos, cfg):
        print(f"  {c.linea()[2:]}")
    print("\nContexto de mercado")
    for c in precios.obtener(cfg.contexto, cfg):
        print(f"  {c.linea()[2:]}")
    return 0


def _cmd_noticias(cfg) -> int:
    from .sources import rss

    print()
    noticias = rss.recopilar(cfg)
    print(f"\n{len(noticias)} titulares:\n")
    for n in noticias:
        print(n.linea())
    return 0


def _cmd_modelos(cfg) -> int:
    from .llm.ollama import ClienteOllama

    cliente = ClienteOllama(cfg)
    if not cliente.disponible():
        print(f"[ERROR] Ollama no responde en {cfg.ollama_host}. Ejecuta: ollama serve")
        return 1
    print("\nInstalados:")
    for m in cliente.listar_modelos():
        print(f"  {m}")
    print("\nPerfiles configurados:")
    for alias, tag in PERFILES_MODELO.items():
        print(f"  {alias:12} -> {tag}")
    print(f"\nPor defecto: {cfg.modelo}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _construir_parser()
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    logging.basicConfig(
        level=logging.DEBUG if args.verboso else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    cfg = cargar_config()

    if args.comando in (None, "analizar"):
        from .analisis import ejecutar

        if getattr(args, "sin_precios", False):
            cfg.incluir_precios = False
        if getattr(args, "horas", None):
            cfg.horas_frescura = args.horas
        modelo = resolver_modelo(getattr(args, "modelo", None), cfg)
        return 0 if ejecutar(cfg, modelo) else 1

    if args.comando == "chat":
        from .chat import ejecutar

        return ejecutar(cfg, args.modelo, args.voz, args.contexto)

    if args.comando == "precios":
        return _cmd_precios(cfg)

    if args.comando == "noticias":
        return _cmd_noticias(cfg)

    if args.comando == "modelos":
        return _cmd_modelos(cfg)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
