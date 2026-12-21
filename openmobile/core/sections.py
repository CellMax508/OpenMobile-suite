"""Definición de las secciones de la interfaz y su etapa de implementación."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    """Metadatos de una sección de la barra lateral."""

    key: str
    title: str
    stage: str
    description: str


SECTIONS: tuple[Section, ...] = (
    Section("home", "Inicio", "2", "Estado general del dispositivo y de la aplicación."),
    Section(
        "devices",
        "Dispositivos",
        "3",
        "Detección USB, ADB y Fastboot, identificación y registro de conexiones.",
    ),
    Section(
        "diagnostics",
        "Diagnóstico",
        "4",
        "Informe técnico: CPU, RAM, almacenamiento, batería, sensores y conectividad.",
    ),
    Section(
        "firmware",
        "Firmware",
        "5",
        "Catálogo local, verificación de checksums y recuperación de software.",
    ),
    Section(
        "data",
        "Administrador de datos",
        "6",
        "Copias de seguridad, explorador de archivos y gestión de aplicaciones.",
    ),
    Section(
        "android_tools",
        "Herramientas Android",
        "3–6",
        "Shell ADB, captura de pantalla y control de entrada (tap, swipe, teclas).",
    ),
    Section(
        "vendor_lab",
        "Laboratorio multimarca",
        "7",
        "Plugins por fabricante: Motorola, Samsung, Xiaomi, Pixel, OnePlus, OPPO, Sony, Nothing y Apple/iPhone.",
    ),
    Section(
        "electronics",
        "Electrónica",
        "8",
        "Visor de esquemas, placas PCB, capas y anotaciones.",
    ),
    Section(
        "service",
        "Servicio técnico",
        "9",
        "Clientes, equipos, órdenes de trabajo, repuestos e informes.",
    ),
    Section(
        "recuperacion",
        "Recuperación",
        "10",
        "Diagnóstico y recuperación asistida de dispositivos Android e iPhone.",
    ),
    Section(
        "settings",
        "Configuración",
        "2",
        "Rutas de almacenamiento, versión y preferencias de la aplicación.",
    ),
)
