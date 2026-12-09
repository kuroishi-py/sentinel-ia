"""Caso CP-26: metricas de la tarea completa y configuracion de monitoreo.

Trazabilidad: EP2 seccion 8.3 (observabilidad), pauta EFT (monitoreo continuo
con Prometheus y Grafana). La API corre con 2 workers de gunicorn: si /metrics
mostrara solo los contadores de quien atiende, Prometheus veria saltos entre
uno y otro y los graficos de Grafana serian ruido.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.decision_api.schemas import Decision
from src.decision_api.telemetry import SharedMetrics, Telemetry, merge_exports

RAIZ = Path(__file__).resolve().parent.parent
MONITOREO = RAIZ / "deploy" / "monitoreo"


def _worker(directorio: Path, nombre: str, aprobadas: int, latencia_ms: float) -> tuple[Telemetry, SharedMetrics]:
    telemetry = Telemetry()
    for _ in range(aprobadas):
        telemetry.observe(Decision.APPROVE, latencia_ms, degraded=False)
    shared = SharedMetrics(telemetry, str(directorio), worker_id=nombre)
    directorio.mkdir(parents=True, exist_ok=True)
    shared.write()
    return telemetry, shared


def _valor(texto: str, serie: str) -> float:
    for linea in texto.splitlines():
        if linea.startswith(serie + " "):
            return float(linea.split()[1])
    raise AssertionError(f"{serie} no esta en /metrics")


class TestCP26MetricasDeLaTarea:
    """CP-26: /metrics responde la suma de todos los workers."""

    def test_metrics_suma_los_dos_workers(self, tmp_path) -> None:
        a, shared_a = _worker(tmp_path, "a", aprobadas=3, latencia_ms=4.0)
        _worker(tmp_path, "b", aprobadas=5, latencia_ms=15.0)

        texto = a.render(shared_a.collect())

        assert _valor(texto, "sentinel_requests_total") == 8
        assert 'sentinel_decisions_total{decision="APPROVE"} 8' in texto
        # El histograma tambien se suma: 3 en el bucket de 5 ms, las 8 en el de 20.
        assert 'sentinel_latency_ms_bucket{le="5"} 3' in texto
        assert 'sentinel_latency_ms_bucket{le="20"} 8' in texto
        assert _valor(texto, "sentinel_latency_ms_sum") == 3 * 4.0 + 5 * 15.0

    def test_el_worker_que_atiende_aporta_sus_valores_en_vivo(self, tmp_path) -> None:
        a, shared_a = _worker(tmp_path, "a", aprobadas=1, latencia_ms=2.0)
        _worker(tmp_path, "b", aprobadas=1, latencia_ms=2.0)
        # Llegan solicitudes despues de la ultima escritura del archivo.
        a.observe(Decision.REJECT, 3.0, degraded=True)

        texto = a.render(shared_a.collect())
        assert _valor(texto, "sentinel_requests_total") == 3
        assert _valor(texto, "sentinel_degraded_total") == 1

    def test_un_archivo_a_medio_escribir_no_tumba_metrics(self, tmp_path) -> None:
        a, shared_a = _worker(tmp_path, "a", aprobadas=2, latencia_ms=2.0)
        (tmp_path / "roto.json").write_text("{no es json", encoding="utf-8")

        assert _valor(a.render(shared_a.collect()), "sentinel_requests_total") == 2

    def test_los_contadores_de_un_worker_que_murio_se_conservan(self, tmp_path) -> None:
        # Si gunicorn reemplaza un worker, el total de la tarea no puede bajar:
        # Prometheus lo leeria como un reinicio del contador.
        a, shared_a = _worker(tmp_path, "a", aprobadas=2, latencia_ms=2.0)
        _worker(tmp_path, "muerto", aprobadas=7, latencia_ms=2.0)

        assert _valor(a.render(shared_a.collect()), "sentinel_requests_total") == 9

    def test_sin_directorio_compartido_expone_solo_el_proceso(self) -> None:
        telemetry = Telemetry()
        telemetry.observe(Decision.APPROVE, 2.0, degraded=False)
        assert _valor(telemetry.render(), "sentinel_requests_total") == 1

    def test_merge_de_nada_es_cero(self) -> None:
        texto = Telemetry().render(merge_exports([]))
        assert _valor(texto, "sentinel_requests_total") == 0


class TestCP26ConfiguracionDeMonitoreo:
    """CP-26: Grafana y las alertas consultan series que la API si expone."""

    @staticmethod
    def _series_expuestas() -> set[str]:
        telemetry = Telemetry()
        telemetry.add_gauge("events_published", "", lambda: 0)
        telemetry.add_gauge("events_dropped", "", lambda: 0)
        nombres = set()
        for linea in telemetry.render().splitlines():
            if linea and not linea.startswith("#"):
                nombres.add(re.split(r"[{ ]", linea, maxsplit=1)[0])
        return nombres

    @staticmethod
    def _series_consultadas() -> set[str]:
        tablero = json.loads((MONITOREO / "grafana" / "dashboards" / "sentinel-ia.json").read_text(encoding="utf-8"))
        textos = [t["expr"] for p in tablero["panels"] for t in p.get("targets", [])]
        textos.append((MONITOREO / "alertas.yml").read_text(encoding="utf-8"))
        return {n for texto in textos for n in re.findall(r"\bsentinel_[a-z0-9_]+", texto)}

    def test_cada_serie_sentinel_consultada_existe(self) -> None:
        faltan = self._series_consultadas() - self._series_expuestas()
        assert not faltan, f"Grafana o las alertas consultan series que /metrics no expone: {sorted(faltan)}"

    def test_el_tablero_usa_la_fuente_de_datos_provisionada(self) -> None:
        tablero = json.loads((MONITOREO / "grafana" / "dashboards" / "sentinel-ia.json").read_text(encoding="utf-8"))
        fuente = (MONITOREO / "grafana" / "provisioning" / "datasources" / "prometheus.yml").read_text(encoding="utf-8")
        assert "uid: prometheus" in fuente
        for panel in tablero["panels"]:
            assert panel["datasource"]["uid"] == "prometheus", panel["title"]

    def test_prometheus_lee_la_api_por_la_red_interna(self) -> None:
        config = (MONITOREO / "prometheus.yml").read_text(encoding="utf-8")
        assert 'targets: ["api:8000"]' in config
        assert "/etc/prometheus/alertas.yml" in config
