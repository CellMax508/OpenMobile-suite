# Rendimiento - OpenMobile Suite

Fecha: 2026-12-20 11:30:23
Plataforma: linux

## Métricas Clave

| Métrica | Objetivo | Resultado | Estado |
|---------|----------|-----------|--------|
| Tiempo de arranque | < 3.0s | 0.45s | ✅ OK |
| Memoria RSS (Base) | < 300 MB | 52.03 MB | ✅ OK |

## Metodología
- Ejecución en modo headless (`QT_QPA_PLATFORM=offscreen`).
- Medición de tiempo desde el inicio del proceso hasta la inicialización completa de servicios.
- Medición de memoria física (RSS) mediante `/proc/[pid]/status`.
- Entorno de ejecución: Debian 13, Python 3.13, PySide6.
