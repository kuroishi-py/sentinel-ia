"""Telemetry (EP2 seccion 5.2).

Expone en /metrics lo que la EP2 lista como metricas de servicio y de modelo
(seccion 8.3), en formato de texto de Prometheus. Ademas calcula p50, p95 y p99
en proceso, porque la pauta de la EP3 pide esos tres percentiles y tenerlos a
mano en el dashboard evita depender de que Prometheus este levantado.

Sin dependencias externas a proposito: una metrica que se cae porque falta un
paquete no sirve de evidencia.
"""

from __future__ import annotations

import contextlib
import json
import os
import threading
from collections import Counter, deque
from collections.abc import Callable
from pathlib import Path

from .schemas import Decision

#: Bordes del histograma de latencia, en milisegundos. Elegidos alrededor del
#: presupuesto del caso: 30 ms interno, 60 ms de corte, 80 ms de la pasarela.
LATENCY_BUCKETS_MS = (1, 2, 5, 10, 20, 30, 40, 60, 80, 100, 250, 500, 1000)

#: Cuantas latencias recientes se guardan para calcular percentiles.
SAMPLE_WINDOW = 10_000


class Telemetry:
    """Contadores y latencias del servicio."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._decisions: Counter[str] = Counter()
        self._counters: Counter[str] = Counter()
        self._buckets: Counter[int] = Counter()
        self._latencies: deque[float] = deque(maxlen=SAMPLE_WINDOW)
        #: Duracion completa de /v1/score en el servidor: lectura y validacion
        #: del JSON, handler y serializacion de la respuesta. ``latency_ms``
        #: (la que viaja en la respuesta) solo cubre el handler.
        self._server_latencies: deque[float] = deque(maxlen=SAMPLE_WINDOW)
        self._latency_sum = 0.0
        self._requests = 0
        #: Valores que se leen al momento del scrape (por ejemplo, eventos
        #: publicados por el publisher, que vive en otro hilo).
        self._gauges: dict[str, tuple[str, Callable[[], float]]] = {}

    def add_gauge(self, name: str, help_text: str, read: Callable[[], float]) -> None:
        """Registra un valor que se lee en cada /metrics como sentinel_<name>."""
        self._gauges[name] = (help_text, read)

    def _read_gauges(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for name, (_help, read) in self._gauges.items():
            try:
                out[name] = float(read())
            except Exception:  # noqa: BLE001 - una metrica rota no tumba /metrics
                out[name] = float("nan")
        return out

    # --- registro ---------------------------------------------------------

    def observe(self, decision: Decision, latency_ms: float, degraded: bool) -> None:
        with self._lock:
            self._requests += 1
            self._decisions[decision.value] += 1
            self._latency_sum += latency_ms
            self._latencies.append(latency_ms)
            for edge in LATENCY_BUCKETS_MS:
                if latency_ms <= edge:
                    self._buckets[edge] += 1
            if degraded:
                self._counters["degraded"] += 1

    def observe_server(self, duration_ms: float) -> None:
        with self._lock:
            self._server_latencies.append(duration_ms)

    def rate_limited(self) -> None:
        self._bump("rate_limited")

    def guard_rejected(self) -> None:
        self._bump("guard_rejected")

    def idempotent_hit(self) -> None:
        self._bump("idempotent_hit")

    def budget_exceeded(self) -> None:
        self._bump("budget_exceeded")

    def auth_rejected(self) -> None:
        self._bump("auth_rejected")

    def store_error(self) -> None:
        self._bump("store_error")

    def _bump(self, name: str) -> None:
        with self._lock:
            self._counters[name] += 1

    # --- lectura ----------------------------------------------------------

    def quantiles(self, server: bool = False) -> dict[str, float]:
        """p50, p95 y p99 de las latencias recientes, en milisegundos."""
        with self._lock:
            samples = sorted(self._server_latencies if server else self._latencies)
        if not samples:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0}
        return {
            "p50": _percentile(samples, 0.50),
            "p95": _percentile(samples, 0.95),
            "p99": _percentile(samples, 0.99),
        }

    def snapshot(self) -> dict[str, object]:
        """Resumen para el dashboard."""
        with self._lock:
            total = self._requests
            decisions = dict(self._decisions)
            counters = dict(self._counters)
            mean = (self._latency_sum / total) if total else 0.0
        # Rechazos que el servicio hizo a proposito (cuota, guardrail, clave),
        # sobre todo lo que llego. No son fallas del servicio, pero sirven para
        # ver cuanto trafico se queda en la puerta.
        rejected = sum(counters.get(k, 0) for k in ("guard_rejected", "rate_limited", "auth_rejected"))
        seen = total + rejected
        return {
            "requests_total": total,
            "decisions": decisions,
            "counters": counters,
            "gauges": self._read_gauges(),
            "latency_mean_ms": round(mean, 3),
            "latency": self.quantiles(),
            "latency_server": self.quantiles(server=True),
            "rejected_rate": round(rejected / seen, 6) if seen else 0.0,
            # Compatibilidad con el nombre anterior.
            "error_rate": round(rejected / seen, 6) if seen else 0.0,
        }

    def export(self) -> dict:
        """Contadores crudos del proceso, para sumarlos con los de otros workers."""
        gauges = self._read_gauges()
        with self._lock:
            return {
                "requests": self._requests,
                "decisions": dict(self._decisions),
                "counters": dict(self._counters),
                "buckets": {str(edge): count for edge, count in self._buckets.items()},
                "latency_sum": self._latency_sum,
                "gauges": gauges,
            }

    def render(self, merged: dict | None = None) -> str:
        """Formato de exposicion de Prometheus.

        ``merged`` es la suma de varios ``export()`` (ver ``SharedMetrics``);
        sin ella se exponen los contadores de este proceso.
        """
        data = merged if merged is not None else self.export()
        total = data["requests"]
        decisions = data["decisions"]
        counters = data["counters"]
        buckets = {int(float(edge)): count for edge, count in data["buckets"].items()}
        latency_sum = data["latency_sum"]
        gauges = data["gauges"]

        lines: list[str] = []

        lines.append("# HELP sentinel_requests_total Solicitudes de scoring atendidas.")
        lines.append("# TYPE sentinel_requests_total counter")
        lines.append(f"sentinel_requests_total {total}")

        lines.append("# HELP sentinel_decisions_total Decisiones por tipo.")
        lines.append("# TYPE sentinel_decisions_total counter")
        for value in (d.value for d in Decision):
            lines.append(f'sentinel_decisions_total{{decision="{value}"}} {decisions.get(value, 0)}')

        for name, help_text in (
            ("degraded", "Decisiones marcadas como degradadas."),
            ("budget_exceeded", "Solicitudes que excedieron el presupuesto interno de latencia."),
            ("guard_rejected", "Solicitudes rechazadas por un guardrail de entrada."),
            ("rate_limited", "Solicitudes rechazadas por cuota."),
            ("idempotent_hit", "Respuestas repetidas por idempotencia."),
            ("auth_rejected", "Solicitudes sin API key valida."),
            ("store_error", "Fallas del store de idempotencia toleradas sin cortar el pago."),
        ):
            lines.append(f"# HELP sentinel_{name}_total {help_text}")
            lines.append(f"# TYPE sentinel_{name}_total counter")
            lines.append(f"sentinel_{name}_total {counters.get(name, 0)}")

        lines.append("# HELP sentinel_latency_ms Latencia de /v1/score en milisegundos.")
        lines.append("# TYPE sentinel_latency_ms histogram")
        for edge in LATENCY_BUCKETS_MS:
            lines.append(f'sentinel_latency_ms_bucket{{le="{edge}"}} {buckets.get(edge, 0)}')
        lines.append(f'sentinel_latency_ms_bucket{{le="+Inf"}} {total}')
        lines.append(f"sentinel_latency_ms_sum {latency_sum:.3f}")
        lines.append(f"sentinel_latency_ms_count {total}")

        for name, value in gauges.items():
            help_text = self._gauges[name][0] if name in self._gauges else name
            lines.append(f"# HELP sentinel_{name} {help_text}")
            lines.append(f"# TYPE sentinel_{name} gauge")
            lines.append(f"sentinel_{name} {value:g}")

        return "\n".join(lines) + "\n"


def merge_exports(exports: list[dict]) -> dict:
    """Suma los ``export()`` de varios procesos en uno."""
    out: dict = {"requests": 0, "decisions": Counter(), "counters": Counter(), "buckets": Counter(),
                 "latency_sum": 0.0, "gauges": {}}
    for data in exports:
        out["requests"] += data.get("requests", 0)
        out["decisions"].update(data.get("decisions", {}))
        out["counters"].update(data.get("counters", {}))
        out["buckets"].update(data.get("buckets", {}))
        out["latency_sum"] += data.get("latency_sum", 0.0)
        for name, value in data.get("gauges", {}).items():
            out["gauges"][name] = out["gauges"].get(name, 0.0) + value
    for key in ("decisions", "counters", "buckets"):
        out[key] = dict(out[key])
    return out


class SharedMetrics:
    """Suma la telemetria de todos los workers de gunicorn de una tarea.

    Cada worker es un proceso con sus propios contadores, y Prometheus, al leer
    /metrics, recibe la respuesta de uno solo al azar: los contadores saltarian
    entre los valores de cada worker. Por eso cada worker escribe sus contadores
    en ``directory`` cada ``interval_s`` segundos, y /metrics responde la suma de
    todos los archivos (con los valores en vivo del proceso que atiende).

    El directorio va en /tmp, que en el contenedor es memoria y comparten los
    workers. El archivo de un worker que murio se conserva a proposito: sus
    contadores siguen siendo parte del total de la tarea, y quitarlos haria que
    el total bajara, que Prometheus lee como un reinicio.
    """

    def __init__(self, telemetry: Telemetry, directory: str, interval_s: float = 1.0, worker_id: str | None = None) -> None:
        self._telemetry = telemetry
        self._dir = Path(directory)
        self._interval = interval_s
        self._own = self._dir / f"{worker_id or os.getpid()}.json"
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self.write()
        self._thread = threading.Thread(target=self._loop, name="shared-metrics", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.write()

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            # Si falla, se reintenta en el proximo ciclo; /metrics sigue con lo ultimo.
            with contextlib.suppress(OSError):
                self.write()

    def write(self) -> None:
        tmp = self._own.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._telemetry.export()), encoding="utf-8")
        os.replace(tmp, self._own)

    def collect(self) -> dict:
        exports = [self._telemetry.export()]
        for path in self._dir.glob("*.json"):
            if path == self._own:
                continue
            try:
                exports.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue  # un archivo a medio escribir no tumba /metrics
        return merge_exports(exports)


def _percentile(sorted_samples: list[float], fraction: float) -> float:
    """Percentil por interpolacion lineal sobre una lista ya ordenada."""
    if not sorted_samples:
        return 0.0
    if len(sorted_samples) == 1:
        return round(sorted_samples[0], 3)
    position = fraction * (len(sorted_samples) - 1)
    lower = int(position)
    upper = min(lower + 1, len(sorted_samples) - 1)
    weight = position - lower
    value = sorted_samples[lower] * (1 - weight) + sorted_samples[upper] * weight
    return round(value, 3)
