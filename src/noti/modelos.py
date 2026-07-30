"""Estructuras de datos compartidas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Noticia:
    titulo: str
    fuente: str
    categoria: str
    url: str = ""
    resumen: str = ""
    publicado: datetime | None = None

    @property
    def antiguedad_horas(self) -> float | None:
        if self.publicado is None:
            return None
        delta = datetime.now(self.publicado.tzinfo) - self.publicado
        return delta.total_seconds() / 3600

    def linea(self, con_hora: bool = True) -> str:
        marca = ""
        if con_hora and self.publicado is not None:
            marca = f" [{self.publicado.strftime('%d/%m %H:%M')}]"
        return f"- ({self.fuente}){marca} {self.titulo}"


@dataclass
class Cotizacion:
    codigo: str
    nombre: str
    precio: float
    cambio_pct: float | None = None
    moneda: str = "USD"
    origen: str = "yahoo"

    def linea(self) -> str:
        if self.precio >= 1000:
            precio = f"{self.precio:,.0f}"
        elif self.precio >= 10:
            precio = f"{self.precio:,.2f}"
        else:
            precio = f"{self.precio:,.4f}"
        cambio = "n/d" if self.cambio_pct is None else f"{self.cambio_pct:+.2f}%"
        return f"- {self.codigo} ({self.nombre}): {precio} {self.moneda} | 24h {cambio}"


@dataclass
class Analisis:
    fecha: datetime
    modelo: str
    texto: str
    noticias: list[Noticia] = field(default_factory=list)
    cotizaciones: list[Cotizacion] = field(default_factory=list)
    ruta: str = ""
