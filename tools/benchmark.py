"""Reproducible micro-benchmark for the small numerical study pipeline."""

from __future__ import annotations

import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter

import numpy as np

from power_system_studio.services.project_service import ProjectService
from power_system_studio.services.study_service import StudyService
from power_system_studio.studies.graph_learning import GNNConfig, train_gnn_surrogate


ROOT = Path(__file__).resolve().parents[1]


def timings(operation, repetitions: int, warmups: int = 1) -> dict[str, float]:
    for _ in range(warmups):
        operation()
    values = []
    for _ in range(repetitions):
        started = perf_counter()
        operation()
        values.append((perf_counter() - started) * 1_000.0)
    return {
        "runs": repetitions,
        "median_ms": round(median(values), 3),
        "p95_ms": round(float(np.percentile(values, 95)), 3),
    }


def main() -> None:
    project = ProjectService.load(ROOT / "examples" / "four_bus_meshed.psstudio.json")
    service = StudyService()
    report = {
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "processor": platform.processor() or "not reported",
            "numpy": np.__version__,
        },
        "newton_raphson_four_bus": timings(
            lambda: service.run_load_flow(project), 500, warmups=20
        ),
        "gnn_default_experiment": timings(
            lambda: train_gnn_surrogate(project, GNNConfig()), 5, warmups=1
        ),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
