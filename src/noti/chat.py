"""REPL conversacional sobre los análisis ya generados."""

from __future__ import annotations

import sys
from pathlib import Path

from . import almacen
from .config import PERFILES_MODELO, Config, resolver_modelo
from .llm.ollama import ClienteOllama, OllamaNoDisponible
from .prompts import prompt_sistema_chat
from .tts import MotorNulo, crear_motor

AYUDA = """
CONVERSACIÓN
  limpiar | clear        Reinicia el historial (el contexto de análisis se mantiene)
  historial              Turnos acumulados en la conversación
  exportar               Guarda la conversación en data/chats/

ANÁLISIS
  analisis               Lista los análisis cargados
  contexto <n>           Recarga los n análisis más recientes (1-5)
  nuevo                  Genera un análisis nuevo y lo recarga

MODELO
  modelo                 Lista los modelos instalados en Ollama
  modelo <nombre>        Cambia de modelo (acepta perfiles: rapido, balanceado, profundo)

VOZ
  voz                    Activa o desactiva la lectura en voz alta
  voz sapi | piper       Cambia de motor
  velocidad <1-5>        Velocidad de la voz SAPI

GENERAL
  ayuda | help           Esta ayuda
  salir | exit           Termina
"""


class Sesion:
    def __init__(self, cfg: Config, modelo: str | None = None, tts: str = "ninguno",
                 n_analisis: int = 2):
        self.cfg = cfg
        self.cliente = ClienteOllama(cfg, resolver_modelo(modelo, cfg))
        self.motor = crear_motor(tts, cfg)
        self.n_analisis = n_analisis
        self.historial: list[dict] = []
        self.analisis: list = []
        self.sistema = ""

    # ------------------------------------------------------------------ #

    def cargar_contexto(self, n: int | None = None) -> bool:
        self.n_analisis = n or self.n_analisis
        self.analisis = almacen.cargar_ultimos(self.n_analisis)
        if not self.analisis:
            return False
        bloques = [
            f"=== INFORME {i} ({almacen.etiqueta(a)}) ===\n\n{a.texto}"
            for i, a in enumerate(self.analisis, 1)
        ]
        self.sistema = prompt_sistema_chat("\n\n".join(bloques), self.cfg)
        return True

    def _mensajes(self) -> list[dict]:
        return [{"role": "system", "content": self.sistema}, *self.historial]

    # ------------------------------------------------------------------ #
    # Comandos
    # ------------------------------------------------------------------ #

    def _cmd_modelo(self, partes: list[str]) -> None:
        instalados = self.cliente.listar_modelos()
        if len(partes) == 1:
            if not instalados:
                print("No se pudo obtener la lista de modelos de Ollama.")
                return
            print("\nModelos instalados:")
            for m in instalados:
                marca = "  <- actual" if m == self.cliente.modelo else ""
                print(f"  {m}{marca}")
            print("\nPerfiles:")
            for alias, tag in PERFILES_MODELO.items():
                print(f"  {alias:12} -> {tag}")
            return

        nuevo = resolver_modelo(partes[1], self.cfg)
        if instalados and nuevo not in instalados:
            print(f"[ERROR] '{nuevo}' no está instalado. Usa: ollama pull {nuevo}")
            return
        self.cliente.modelo = nuevo
        self.historial = []
        print(f"Modelo cambiado a {nuevo}. Historial reiniciado.")

    def _cmd_voz(self, partes: list[str]) -> None:
        if len(partes) == 1:
            if isinstance(self.motor, MotorNulo):
                print("La voz está desactivada. Usa: voz sapi  |  voz piper")
            else:
                self.motor.detener()
                self.motor = MotorNulo()
                print("Voz desactivada.")
            return

        destino = partes[1]
        if destino not in ("sapi", "piper", "ninguno"):
            print("Uso: voz [sapi|piper|ninguno]")
            return
        self.motor = crear_motor(destino, self.cfg)
        if isinstance(self.motor, MotorNulo) and destino != "ninguno":
            print(f"[ERROR] El motor '{destino}' no está disponible.")
        else:
            print(f"Voz: {self.motor.nombre}.")

    def _cmd_velocidad(self, partes: list[str]) -> None:
        if len(partes) < 2 or not partes[1].isdigit() or not 1 <= int(partes[1]) <= 5:
            print("Uso: velocidad <1-5>  (1 lento, 3 normal, 5 rápido)")
            return
        nivel = int(partes[1])
        self.cfg.velocidad_sapi = nivel
        if hasattr(self.motor, "velocidad"):
            self.motor.velocidad(nivel)
            print(f"Velocidad ajustada a {nivel}/5.")
        else:
            print(f"Velocidad guardada ({nivel}/5); se aplicará al activar SAPI.")

    def _cmd_nuevo(self) -> None:
        from .analisis import ejecutar

        ruta = ejecutar(self.cfg, self.cliente.modelo)
        if ruta is None:
            print("[ERROR] No se pudo generar el análisis.")
            return
        self.cargar_contexto()
        self.historial = []
        print("Contexto recargado, historial reiniciado.")

    # ------------------------------------------------------------------ #

    def _procesar_comando(self, entrada: str) -> bool:
        """Devuelve True si la entrada era un comando (y ya se atendió)."""
        cmd = entrada.lower()
        partes = cmd.split()
        raiz = partes[0]

        if cmd in ("salir", "exit", "quit"):
            raise SystemExit(0)

        if cmd in ("ayuda", "help", "?"):
            print(AYUDA)
        elif cmd in ("limpiar", "clear"):
            self.historial = []
            print("Historial limpiado. El contexto de análisis se mantiene.")
        elif cmd == "historial":
            print(f"{len(self.historial) // 2} turno(s), {len(self.historial)} mensajes.")
        elif cmd == "exportar":
            if not self.historial:
                print("No hay conversación que exportar.")
            else:
                ruta = almacen.exportar_chat(self.historial, self.cliente.modelo)
                print(f"Guardado en: {ruta}")
        elif cmd == "analisis":
            for a in self.analisis:
                print(f"\n--- {almacen.etiqueta(a)} ({Path(a.ruta).name}) ---")
                print("\n".join(a.texto.splitlines()[:15]))
                print("  [...]")
        elif raiz == "contexto":
            n = int(partes[1]) if len(partes) > 1 and partes[1].isdigit() else 2
            n = max(1, min(n, 5))
            if self.cargar_contexto(n):
                self.historial = []
                print(f"{len(self.analisis)} análisis cargados. Historial reiniciado.")
            else:
                print("No se encontraron análisis.")
        elif cmd == "nuevo":
            self._cmd_nuevo()
        elif raiz == "modelo":
            self._cmd_modelo(partes)
        elif raiz == "voz":
            self._cmd_voz(partes)
        elif raiz == "velocidad":
            self._cmd_velocidad(partes)
        else:
            return False
        return True

    # ------------------------------------------------------------------ #

    def bucle(self) -> None:
        while True:
            try:
                entrada = input("\n> ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nHasta luego.")
                return

            if not entrada:
                continue

            try:
                if self._procesar_comando(entrada):
                    continue
            except SystemExit:
                print("Hasta luego.")
                return

            self.historial.append({"role": "user", "content": entrada})
            print()
            try:
                respuesta = self.cliente.chatear(self._mensajes())
            except (OllamaNoDisponible, RuntimeError) as e:
                print(f"\n[ERROR] {e}")
                self.historial.pop()
                continue

            if not respuesta.texto:
                self.historial.pop()
                continue

            self.historial.append({"role": "assistant", "content": respuesta.texto})
            if not isinstance(self.motor, MotorNulo):
                print("[leyendo...]")
                try:
                    self.motor.hablar(respuesta.texto)
                except KeyboardInterrupt:
                    self.motor.detener()
                    print("[lectura interrumpida]")


def ejecutar(cfg: Config, modelo: str | None = None, tts: str = "ninguno",
             n_analisis: int = 2) -> int:
    sesion = Sesion(cfg, modelo, tts, n_analisis)

    print()
    print("=" * 66)
    print("  NOTI CHAT — conversación sobre los análisis")
    print(f"  Modelo : {sesion.cliente.modelo}")
    print(f"  Voz    : {sesion.motor.nombre}")
    print("=" * 66)

    if not sesion.cliente.disponible():
        print(f"\n[ERROR] Ollama no responde en {cfg.ollama_host}. Ejecuta: ollama serve")
        return 1

    if not sesion.cargar_contexto():
        print("\n[ERROR] No hay análisis en data/analisis/.")
        print("        Genera uno con: noti analizar")
        return 1

    print("\nAnálisis cargados:")
    for i, a in enumerate(sesion.analisis, 1):
        print(f"  [{i}] {Path(a.ruta).name} — {almacen.etiqueta(a)}")
    print("\nEscribe 'ayuda' para ver los comandos.")
    print("-" * 66)

    sesion.bucle()
    return 0


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["chat", *(argv or sys.argv[1:])])
