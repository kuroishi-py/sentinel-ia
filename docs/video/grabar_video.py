"""Graba el video de la demo EFT de SENTINEL-IA con el sistema local real.

Uso (con el sistema arriba, la precarga hecha y playwright con webkit):
    SENTINEL_IMAGE=sentinel-ia:<commit> python docs/video/grabar_video.py . <url_de_la_corrida_ci> [<html_testeo>]

Deja reports/video/salida/*.webm (pasar a MP4 con ffmpeg). Las salidas de
terminal que muestra estan en docs/video/salidas/*.txt, capturadas en vivo
antes de grabar. Durante la grabacion corre k6 a 116 tx/s y apaga y vuelve a
levantar el shap-worker para mostrar la alerta.
"""

from __future__ import annotations

import html
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(sys.argv[1]).resolve()
AQUI = REPO / "reports" / "video"
RUN_CI = sys.argv[2]
TESTEO_HTML = Path(sys.argv[3]) if len(sys.argv) > 3 else None
SALIDAS = Path(__file__).parent / "salidas"
PAGINAS = AQUI / "paginas"
PAGINAS.mkdir(parents=True, exist_ok=True)
W, H = 1280, 720
# Misma imagen que dejo deploy/desplegar_local.sh: compose no debe recrear nada.
ENV = {**os.environ, "SENTINEL_IMAGE": os.environ.get("SENTINEL_IMAGE", "sentinel-ia:local")}

ESTILO = """
body { margin:0; background:#0f1724; color:#e8edf3; font-family: Arial, sans-serif; }
.tarjeta { height:100vh; display:flex; flex-direction:column; justify-content:center; padding:0 90px; }
.tarjeta h1 { font-size:64px; margin:0 0 12px 0; }
.tarjeta p { font-size:26px; color:#9fb0c4; margin:6px 0; }
.chips span { display:inline-block; padding:8px 18px; border-radius:20px; font-weight:bold; margin-right:10px; font-size:18px; }
.term { padding:28px 40px 120px 40px; }
.term h2 { font-size:22px; color:#9fb0c4; margin:0 0 14px 0; font-weight:normal; }
pre { font-family: Consolas, 'Courier New', monospace; font-size:16px; line-height:1.45; margin:0; white-space:pre-wrap; }
.ok { color:#4cc38a; } .warn { color:#f0b429; } .err { color:#ff6b6b; } .cmd { color:#7cb7ff; }
.img { display:flex; justify-content:center; align-items:flex-start; height:100vh; background:#fff; }
.img img { max-height: 610px; max-width: 1240px; margin-top:10px; }
"""


def pagina(nombre: str, cuerpo: str) -> str:
    p = PAGINAS / f"{nombre}.html"
    p.write_text(f"<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><style>{ESTILO}</style></head><body>{cuerpo}</body></html>", encoding="utf-8")
    return p.as_uri()


def terminal(nombre: str, titulo: str, archivo: str) -> str:
    lineas = []
    for linea in (SALIDAS / archivo).read_text(encoding="utf-8").splitlines():
        t = html.escape(linea)
        if linea.startswith("$"):
            t = f"<span class=cmd>{t}</span>"
        elif "[OK]" in linea or " passed" in linea or "All checks passed" in linea or "healthy" in linea or "Todo en orden" in linea:
            t = f"<span class=ok>{t}</span>"
        elif linea[:3] in ("401", "422", "404"):
            t = f"<span class=warn>{t}</span>"
        elif linea[:3] == "200":
            t = f"<span class=ok>{t}</span>"
        lineas.append(t)
    capturado = datetime.fromtimestamp((SALIDAS / archivo).stat().st_mtime).strftime("%d-%m-%Y %H:%M")
    return pagina(nombre, f"<div class=term><h2>{html.escape(titulo)} · salida real, capturada el {capturado}</h2><pre>{chr(10).join(lineas)}</pre></div>")


def imagen(nombre: str, ruta: Path) -> str:
    return pagina(nombre, f"<div class=img><img src='{ruta.as_uri()}'></div>")


SUBTITULO_JS = """
(texto) => {
  let d = document.getElementById('__sub');
  if (!d) {
    d = document.createElement('div');
    d.id = '__sub';
    d.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483647;background:rgba(15,23,36,0.92);' +
      'color:#fff;font:600 22px Arial,sans-serif;padding:14px 28px;border-top:3px solid #E3A21A;line-height:1.35';
    document.documentElement.appendChild(d);
  }
  d.innerHTML = texto;
}
"""


def subtitulo(page, texto: str) -> None:
    try:
        page.evaluate(SUBTITULO_JS, texto)
    except Exception:
        pass


def escena(page, url: str, texto: str, segundos: float, espera: str = "load", despues=None) -> None:
    page.goto(url, wait_until=espera, timeout=60_000)
    subtitulo(page, texto)
    inicio = time.time()
    if despues:
        despues(page)
        subtitulo(page, texto)
    resto = segundos - (time.time() - inicio)
    while resto > 0:
        # Las apps de una sola pagina pueden redibujar el documento: se repone el subtitulo.
        time.sleep(min(2.0, resto))
        subtitulo(page, texto)
        resto = segundos - (time.time() - inicio)


def bajar(page, pasos: int, pausa: float = 1.2, delta: int = 350) -> None:
    page.mouse.move(W // 2, H // 2)
    for _ in range(pasos):
        page.mouse.wheel(0, delta)
        time.sleep(pausa)


def compose(*args: str) -> None:
    subprocess.run(["docker", "compose", *args], cwd=REPO, check=False, capture_output=True, env=ENV)


def main() -> None:
    portada = pagina("portada", """<div class=tarjeta>
<p>Equipo 7 · ITY1102 Arquitectura de Sistemas IA · Evaluación Final Transversal</p>
<h1>SENTINEL-IA</h1>
<p>Detección de fraude en tiempo real: cada pago se aprueba, se revisa o se rechaza antes de autorizarse,
y cada revisión llega a Fraud Ops con su explicación.</p>
<p class=chips style='margin-top:26px'><span style='background:#2E9E6B'>APROBAR</span><span style='background:#E3A21A;color:#14202E'>REVISAR</span><span style='background:#D64545'>RECHAZAR</span></p>
<p style='margin-top:30px;font-size:20px'>Martínez · Farenden · Peña y Lillo · Pavón — demo grabada sobre el sistema local (docker compose)</p></div>""")
    cierre = pagina("cierre", """<div class=tarjeta>
<h1 style='font-size:46px'>Resultados</h1>
<p>p99 de 4,5 ms a 116 tx/s (meta: 100 ms) · 28 ms en AWS frente a 660 ms con SageMaker</p>
<p>Precision 0,87 y recall 0,83 · 63 alertas falsas contra 6.396 del motor de reglas</p>
<p>119 pruebas en 26 casos · CI con test, build y deploy · 6 alertas en Prometheus</p>
<p style='margin-top:30px;font-size:20px'>Repositorio: github.com/kuroishi-py/sentinel-ia · Documentación: docs/arc42</p></div>""")

    consola = "https://localhost:8444"
    with sync_playwright() as p:
        navegador = p.webkit.launch()
        ctx = navegador.new_context(viewport={"width": W, "height": H}, ignore_https_errors=True,
                                    record_video_dir=str(AQUI / "salida"), record_video_size={"width": W, "height": H},
                                    locale="es-CL")
        page = ctx.new_page()

        escena(page, portada, "Demo de la Evaluación Final Transversal · todo lo que sigue corre en vivo en el equipo del grupo", 8)
        escena(page, imagen("c4", REPO / "docs/diagramas/c4_2_contenedores.png"),
               "Arquitectura (C4 nivel 2): el pago pasa por el borde TLS, la API y Redis; la explicación viaja aparte por RabbitMQ", 12)
        escena(page, terminal("ps", "docker compose ps", "01_ps.txt"),
               "Sistema desplegado: 8 servicios en contenedores, con Prometheus y Grafana · Paso de testeo 4: entorno de prueba", 10)
        escena(page, RUN_CI, "CI/CD en GitHub Actions: pruebas, build de la imagen y deploy (imagen entregada por commit) · Paso de testeo 10", 14,
               espera="domcontentloaded")

        # Carga de fondo para que Grafana tenga datos cuando se muestre.
        k6 = subprocess.Popen(["docker", "compose", "--profile", "carga", "run", "--rm", "-e", "DURACION=210s", "-e", "TASA=116", "k6"],
                              cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)

        escena(page, f"{consola}/?vista=probar&escenario=ato",
               "Toma de cuenta: dispositivo nuevo en el extranjero y comercio riesgoso → la API rechaza en milisegundos", 34,
               espera="domcontentloaded", despues=lambda pg: (time.sleep(8), bajar(pg, 2, 2.0)))
        subtitulo(page, "La explicación SHAP llegó por RabbitMQ: qué empujó hacia fraude y qué en contra · Paso de testeo 6: punta a punta")
        bajar(page, 2, 3.0)
        time.sleep(6)
        escena(page, f"{consola}/?vista=probar&escenario=tarjeta",
               "Prueba de tarjeta: compras de mil pesos en minutos; las primeras pasan, con la velocidad empiezan los rechazos", 26,
               espera="domcontentloaded", despues=lambda pg: (time.sleep(8), bajar(pg, 3, 2.0)))
        escena(page, f"{consola}/?vista=modelo",
               "Paso de testeo 7, validación del modelo: precision 0,87 y recall 0,83 en 14 días no vistos; mismo orden con fraude real (ULB)", 22,
               espera="domcontentloaded", despues=lambda pg: (time.sleep(6), bajar(pg, 4, 2.0)))
        escena(page, "https://localhost:8443/docs",
               "API REST documentada (OpenAPI 3.1): POST /v1/score exige X-API-Key", 10, espera="domcontentloaded")
        escena(page, terminal("postman", "Colección de Postman", "04_postman.txt"),
               "Consumo de la API: 401 sin clave, compra normal aprobada, idempotencia, 422 con un número de tarjeta, /metrics oculto", 16)
        escena(page, terminal("seguridad", "Seguridad y punta a punta", "03_e2e_seguridad.txt"),
               "Paso de testeo 9, seguridad: TLS 1.3 (1.2 rechazado), API key, HSTS, endpoints de operación ocultos", 15)
        escena(page, terminal("pytest", "Pruebas unitarias e integración", "02_pytest.txt"),
               "Pasos de testeo 5 y 6: 113 pruebas unitarias y de integración con Redis real, y 6 de punta a punta", 12)

        def rabbit(pg):
            try:
                pg.fill("input[name=username]", "guest", timeout=8000)
                pg.fill("input[name=password]", "guest")
                pg.click("input[type=submit]")
                time.sleep(3)
                pg.goto("http://localhost:15672/#/queues", wait_until="domcontentloaded")
            except Exception:
                pass
        escena(page, "http://localhost:15672/", "RabbitMQ: la cola shap.cases recibe cada decisión y el shap-worker la consume", 14,
               espera="domcontentloaded", despues=rabbit)

        escena(page, "http://localhost:3000/d/sentinel-ia?orgId=1&kiosk&from=now-5m&to=now&refresh=5s",
               "Paso de testeo 8, carga: k6 a 116 tx/s · Grafana muestra solicitudes, p99 interno, decisiones y el bus de eventos", 16,
               espera="domcontentloaded")
        # Resiliencia: se apaga el worker con la carga corriendo; Grafana muestra la cola creciendo.
        compose("stop", "worker")
        texto_grafana = "Resiliencia: apagamos el shap-worker. Los pagos siguen aprobándose; crece la cola «Esperando explicación»"
        fin = time.time() + 26
        while time.time() < fin:
            subtitulo(page, texto_grafana)
            time.sleep(2)
        escena(page, "http://localhost:9090/alerts?search=Explicaciones",
               "Prometheus detecta que nadie consume las explicaciones: la alerta pasa de pendiente a disparada", 4,
               espera="domcontentloaded")
        fin = time.time() + 45
        while time.time() < fin:
            time.sleep(6)
            page.reload(wait_until="domcontentloaded")
            texto = page.inner_text("body")
            subtitulo(page, "Prometheus detecta que nadie consume las explicaciones: la alerta pasa de pendiente a disparada")
            # El filtro "Firing (0)" siempre esta escrito: hay que esperar "Firing (1)".
            if "Firing (1)" in texto and "ExplicacionesSinConsumidor (1 active)" in texto:
                break
        page.get_by_text("ExplicacionesSinConsumidor").first.click(timeout=3000) if page.get_by_text("ExplicacionesSinConsumidor").count() else None
        subtitulo(page, "La alerta ExplicacionesSinConsumidor se disparó · volvemos a levantar el worker y se resuelve sola")
        time.sleep(8)
        compose("start", "worker")

        if TESTEO_HTML and TESTEO_HTML.exists():
            escena(page, TESTEO_HTML.as_uri(), "Los diez pasos del proceso de testeo, cada uno con su evidencia en el repositorio (docs/TESTEO_10_PASOS.md)", 18,
                   despues=lambda pg: (time.sleep(5), bajar(pg, 3, 2.5)))
        escena(page, cierre, "Gracias · SENTINEL-IA, Equipo 7", 9)

        ctx.close()
        navegador.close()
        k6.wait(timeout=300)
    print("video en", AQUI / "salida")


if __name__ == "__main__":
    main()
