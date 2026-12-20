#!/usr/bin/env python3
"""
scripts/bench_perf.py — Benchmarking de rendimiento para OpenMobile Suite.
Mide tiempo de arranque y consumo de memoria (RSS).
"""
import os
import subprocess
import sys
import time


def measure():
    print("--- Iniciando Benchmark de Rendimiento ---")

    # Configuración
    venv_python = ".venv/bin/python"
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONPATH"] = os.getcwd()

    cmd = [venv_python, "-m", "openmobile"]

    start_time = time.time()
    # Ejecutamos y esperamos a que imprima el inicio del servicio de detección
    # que es lo último que hace antes de entrar en el loop de Qt.
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        text=True
    )

    startup_duration = 0
    rss_kb = 0

    try:
        for line in process.stdout:
            # print(f"DEBUG: {line.strip()}") # Opcional
            if "Servicio de detección de dispositivos iniciado" in line:
                startup_duration = time.time() - start_time

                # Medir RSS desde /proc
                with open(f"/proc/{process.pid}/status", "r") as f:
                    for sline in f:
                        if sline.startswith("VmRSS:"):
                            rss_kb = int(sline.split()[1])
                            break
                break

            # Timeout de seguridad si algo falla
            if time.time() - start_time > 10:
                print("ERROR: Timeout esperando el arranque.")
                break

    finally:
        process.terminate()
        process.wait()

    rss_mb = rss_kb / 1024

    print(f"Tiempo de arranque (headless): {startup_duration:.2f}s")
    print(f"Memoria RSS: {rss_mb:.2f} MB")

    # Validar objetivos
    success = True
    if startup_duration > 3.0:
        print("FALLO: Tiempo de arranque > 3s")
        success = False
    if rss_mb > 300:
        print("FALLO: Memoria RSS > 300MB")
        success = False

    if success:
        print("RESULTADO: Criterios de rendimiento CUMPLIDOS.")

    return startup_duration, rss_mb

def generate_report(startup, rss):
    report = f"""# Rendimiento - OpenMobile Suite

Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}
Plataforma: {sys.platform}

## Métricas Clave

| Métrica | Objetivo | Resultado | Estado |
|---------|----------|-----------|--------|
| Tiempo de arranque | < 3.0s | {startup:.2f}s | {'✅ OK' if startup < 3.0 else '❌ FAIL'} |
| Memoria RSS (Base) | < 300 MB | {rss:.2f} MB | {'✅ OK' if rss < 300 else '❌ FAIL'} |

## Metodología
- Ejecución en modo headless (`QT_QPA_PLATFORM=offscreen`).
- Medición de tiempo desde el inicio del proceso hasta la inicialización completa de servicios.
- Medición de memoria física (RSS) mediante `/proc/[pid]/status`.
- Entorno de ejecución: Debian 13, Python 3.13, PySide6.
"""
    with open("docs/RENDIMIENTO.md", "w") as f:
        f.write(report)
    print("Reporte generado en docs/RENDIMIENTO.md")

if __name__ == "__main__":
    s, r = measure()
    generate_report(s, r)
