"""Parser propio de Gerber RS-274X (sin dependencias externas).

Interpreta la sintaxis mínima necesaria para renderizar capas de placa
impresa en el visor de electrónica:

* ``%FSLAX..Y..`` — formato de coordenadas (dígitos enteros y decimales).
* ``%MOIN`` / ``%MOMP`` — unidades milímetros o pulgadas.
* ``%ADDnnC,diam``, ``%ADDnnR,w,h``, ``%ADDnnO,w,h`` — aberturas
  circular, rectangular y objeto (obround).
* ``D01`` — trazo (dibujo línea), ``D02`` — desplazamiento sin trazo,
  ``D03`` — flash (marcado con la abertura activa).
* ``G01`` — interpolación lineal.
* ``G36`` / ``G37`` — inicio y fin de región (se registran, sin relleno).

Cada comando no soportado genera una advertencia visible ("no soportado")
sin inventar geometría. El resultado es una estructura de capas con
primitivas (líneas y flashes) listas para pintar en el canvas.

La salida no es un renderizador: devuelve datos geométricos; el visor
encargado de decidir colores, visibilidad y zoom.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field


class UnsupportedCommandWarning:
    """Advertencia de un comando Gerber no soportado en la ETAPA 8."""

    def __init__(self, command: str, line_no: int, detail: str = "") -> None:
        self.command = command
        self.line_no = line_no
        self.detail = detail

    def __str__(self) -> str:
        if self.detail:
            return f"no soportado: {self.command} (línea {self.line_no}): {self.detail}"
        return f"no soportado: {self.command} (línea {self.line_no})"


@dataclass(frozen=True)
class ApertureCircle:
    """Abertura circular."""

    id: str
    diameter: float


@dataclass(frozen=True)
class ApertureRect:
    """Abertura rectangular."""

    id: str
    width: float
    height: float


@dataclass(frozen=True)
class ApertureObject:
    """Abertura objeto/obround."""

    id: str
    width: float
    height: float


@dataclass(frozen=True)
class LinePrimitive:
    """Segmento de línea entre dos puntos (coordenadas ya escaladas)."""

    aperture_id: str
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class FlashPrimitive:
    """Flash (marcado) en una posición con una abertura."""

    aperture_id: str
    x: float
    y: float


@dataclass
class GerberLayer:
    """Una capa Gerber con sus aberturas, primitivas y advertencias."""

    name: str
    apertures: dict[str, ApertureCircle | ApertureRect | ApertureObject] = field(
        default_factory=dict
    )
    lines: list[LinePrimitive] = field(default_factory=list)
    flashes: list[FlashPrimitive] = field(default_factory=list)
    warnings: list[UnsupportedCommandWarning] = field(default_factory=list)
    unit_mm: bool = True
    visible: bool = True


@dataclass(frozen=True)
class GerberDocument:
    """Documento Gerber: una o más capas y advertencias globales."""

    filename: str
    layers: list[GerberLayer]
    warnings: list[UnsupportedCommandWarning] = field(default_factory=list)

    def primary_layer(self) -> GerberLayer | None:
        """Devuelve la primera capa (o None si no hay capas)."""
        return self.layers[0] if self.layers else None


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

_FORMAT_RE = re.compile(r"%FS[LTA][LTA]X([0-9]+)([0-9]+)Y([0-9]+)([0-9]+)")
_UNITS_RE = re.compile(r"%MO(IN|MP|MM)\*?%?", re.IGNORECASE)
_APERTURE_CIRCLE_RE = re.compile(r"%ADD([0-9]+)C,([0-9.]+)\*?%?", re.IGNORECASE)
_APERTURE_RECT_RE = re.compile(r"%ADD([0-9]+)R,([0-9.]+),([0-9.]+)\*?%?", re.IGNORECASE)
_APERTURE_OBJ_RE = re.compile(r"%ADD([0-9]+)O,([0-9.]+),([0-9.]+)\*?%?", re.IGNORECASE)
_COORD_X_RE = re.compile(r"X(-?[0-9.]+)")
_COORD_Y_RE = re.compile(r"Y(-?[0-9.]+)")
_COORD_D_RE = re.compile(r"D([0-9]+)")
_G01_RE = re.compile(r"G01", re.IGNORECASE)


def _scale_number(text: str, int_digits: int, dec_digits: int) -> float:
    """Convierte una coordenada Gerber (formato FS) a valor escalado."""
    value = float(text)
    return float(value / (10 ** dec_digits))


def _parse_aperture_id(text: str) -> str:
    return text


def parse_gerber(text: str, filename: str = "documento.gerber") -> GerberDocument:
    """Parsea texto Gerber RS-274X y devuelve una estructura de capas.

    El parser es intencionalmente limitado: solo soporta los comandos
    documentados. Cualquier otro comando genera una advertencia y se ignora
    (no se inventa geometría).
    """
    layers: list[GerberLayer] = []
    warnings: list[UnsupportedCommandWarning] = []
    unit_mm = True
    int_digits = 2
    dec_digits = 4

    # Estado del cursor actual (en unidades del archivo, sin escalar).
    cursor_x: float | None = None
    cursor_y: float | None = None
    # Apertura activa: por defecto la apertura 1 (estándar RS-274X).
    active_aperture: str = "1"

    # Capa actual: se crea de inmediato (un documento Gerber = una capa).
    current_layer = GerberLayer(name="capa 1", unit_mm=unit_mm)
    layers.append(current_layer)

    lines = text.splitlines()
    for line_no, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue

        # Comandos entre %
        if line.startswith("%"):
            # Unidad
            m = _UNITS_RE.search(line)
            if m:
                unit_mm = m.group(1).upper() != "IN"  # MOMM/MOMP -> milímetros; MOIN -> pulgadas
                continue

            # Formato
            m = _FORMAT_RE.search(line)
            if m:
                int_digits = int(m.group(1))
                dec_digits = int(m.group(2))
                continue

            # Abertura circular
            m = _APERTURE_CIRCLE_RE.search(line)
            if m:
                aperture_id = _parse_aperture_id(m.group(1))
                diameter = float(m.group(2))
                if current_layer is not None:
                    current_layer.apertures[aperture_id] = ApertureCircle(
                        id=aperture_id, diameter=diameter
                    )
                continue

            # Abertura rectangular
            m = _APERTURE_RECT_RE.search(line)
            if m:
                aperture_id = _parse_aperture_id(m.group(1))
                width = float(m.group(2))
                height = float(m.group(3))
                if current_layer is not None:
                    current_layer.apertures[aperture_id] = ApertureRect(
                        id=aperture_id, width=width, height=height
                    )
                continue

            # Abertura objeto/obround
            m = _APERTURE_OBJ_RE.search(line)
            if m:
                aperture_id = _parse_aperture_id(m.group(1))
                width = float(m.group(2))
                height = float(m.group(3))
                if current_layer is not None:
                    current_layer.apertures[aperture_id] = ApertureObject(
                        id=aperture_id, width=width, height=height
                    )
                continue

            # Región
            if line.upper().startswith("G36"):
                continue
            if line.upper().startswith("G37"):
                continue

            # Otros comandos % no reconocidos -> advertencia
            warnings.append(UnsupportedCommandWarning(line, line_no))
            continue

        # Línea con coordenadas / D-codes
        x_match = _COORD_X_RE.search(line)
        y_match = _COORD_Y_RE.search(line)
        d_match = _COORD_D_RE.search(line)
        if x_match is None and y_match is None and d_match is None:
            # No coordenada ni D-code: no es una línea de movimiento.
            pass
        else:
            x_text = x_match.group(1) if x_match else None
            y_text = y_match.group(1) if y_match else None
            d_code = d_match.group(1) if d_match else None

            prev_x = cursor_x
            prev_y = cursor_y

            if x_text is not None:
                cursor_x = _scale_number(x_text, int_digits, dec_digits)
                if not unit_mm:
                    cursor_x *= 25.4
            if y_text is not None:
                cursor_y = _scale_number(y_text, int_digits, dec_digits)
                if not unit_mm:
                    cursor_y *= 25.4

            if d_code is not None:
                d_value = int(d_code)
                if d_value in (1, 2, 3):
                    if d_value == 1:
                        # Trazo: línea desde cursor previo hasta nuevo.
                        if (
                            current_layer is not None
                            and prev_x is not None
                            and prev_y is not None
                            and cursor_x is not None
                            and cursor_y is not None
                        ):
                            current_layer.lines.append(
                                LinePrimitive(
                                    aperture_id=active_aperture,
                                    x1=prev_x,
                                    y1=prev_y,
                                    x2=cursor_x,
                                    y2=cursor_y,
                                )
                            )
                    elif d_value == 2:
                        # Desplazamiento sin trazo: nada que hacer.
                        pass
                    elif d_value == 3:
                        # Flash en posición actual con abertura activa.
                        if (
                            current_layer is not None
                            and cursor_x is not None
                            and cursor_y is not None
                        ):
                            current_layer.flashes.append(
                                FlashPrimitive(
                                    aperture_id=active_aperture,
                                    x=cursor_x,
                                    y=cursor_y,
                                )
                            )
                else:
                    # D10, D11... seleccionan la abertura activa por número.
                    active_aperture = str(d_value)
            continue

        # G01 (interpolación lineal) -> se asume implícito con D01
        if _G01_RE.search(line):
            continue

        # M02 / M30 — fin de programa (reconocido, sin geometría).
        if line.upper().startswith("M02") or line.upper().startswith("M30"):
            continue

        # Cualquier otra línea no reconocida -> advertencia sin inventar.
        warnings.append(UnsupportedCommandWarning(line, line_no))

    return GerberDocument(filename=filename, layers=layers, warnings=warnings)


def parse_gerber_file(path: os.PathLike, filename: str | None = None) -> GerberDocument:
    """Lee un archivo Gerber desde disco y lo parsea."""
    from pathlib import Path

    path = Path(path)
    if filename is None:
        filename = path.name
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_gerber(text, filename=filename)


def summarize(document: GerberDocument) -> str:
    """Resumen legible del documento (útil para logs/UI)."""
    lines = [f"Gerber: {document.filename} ({len(document.layers)} capa(s))"]
    for layer in document.layers:
        lines.append(
            f"  - {layer.name}: {len(layer.lines)} líneas, "
            f"{len(layer.flashes)} flashes, {len(layer.apertures)} aberturas"
        )
        for warning in layer.warnings:
            lines.append(f"    advertencia: {warning}")
    for warning in document.warnings:
        lines.append(f"  advertencia: {warning}")
    return "\n".join(lines)
