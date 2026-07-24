"""Physics-labeled scenario generation for the GNN surrogate experiment.

Every training label in this module is produced by the application's own
Newton-Raphson solver on a randomly perturbed copy of the user's network.
Nothing is hand-written or mocked; a scenario that fails to converge is
simply discarded.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from power_system_studio.domain.enums import BusType, PowerFlowMethod, StudyStatus
from power_system_studio.domain.project import NetworkProject
from power_system_studio.domain.results import LoadFlowResult
from power_system_studio.services.project_service import ProjectService
from power_system_studio.services.study_service import StudyService
from power_system_studio.studies.common.network_model import build_network_case

FEATURE_NAMES: tuple[str, ...] = (
    "Net scheduled P (pu)",
    "Net scheduled Q (pu)",
    "Slack bus flag",
    "PV bus flag",
    "PQ bus flag",
    "Scheduled |V| start (pu)",
)

# Perturbation ranges keep scenarios electrically plausible for a small grid.
LOAD_P_RANGE = (0.55, 1.35)
LOAD_Q_RANGE = (0.55, 1.35)
GENERATOR_P_RANGE = (0.75, 1.25)


class GNNCancelled(Exception):
    """Raised when the user cancels the experiment before it can finish."""


@dataclass(slots=True)
class GNNDataset:
    """Dense arrays for one surrogate experiment on a fixed topology."""

    bus_ids: list[str]
    bus_names: list[str]
    bus_types: list[BusType]
    # features: (scenarios, buses, features); labels: (scenarios, buses, 2)
    # where label 0 is |V| in pu and label 1 is the angle in radians.
    features: NDArray[np.float64]
    labels: NDArray[np.float64]
    adjacency_normalized: NDArray[np.float64]
    requested_scenarios: int
    attempted_scenarios: int
    converged_scenarios: int
    invalid_scenarios: int
    divergent_scenarios: int


def normalized_adjacency(ybus: NDArray[np.complex128]) -> NDArray[np.float64]:
    """Return symmetric-normalized message weights derived from the Y-bus.

    Off-diagonal admittance magnitudes become edge weights, every node keeps a
    self-loop, and the matrix is scaled as D^-1/2 (A + I) D^-1/2 exactly like a
    graph convolution so repeated propagation stays numerically stable.
    """

    size = ybus.shape[0]
    weights = np.abs(ybus.copy())
    np.fill_diagonal(weights, 0.0)
    weights[weights < 1e-9] = 0.0
    peak = weights.max()
    if peak > 0.0:
        weights = weights / peak
    adjacency = weights + np.eye(size)
    degree = adjacency.sum(axis=1)
    inverse_sqrt = 1.0 / np.sqrt(np.maximum(degree, 1e-12))
    return (inverse_sqrt[:, None] * adjacency * inverse_sqrt[None, :]).astype(float)


def scenario_features(project: NetworkProject) -> NDArray[np.float64]:
    """Return the (buses, features) input matrix the GNN sees for one scenario."""

    case = build_network_case(project)
    rows = []
    for index, bus_type in enumerate(case.bus_types):
        rows.append(
            [
                case.specified_p_pu[index],
                case.specified_q_pu[index],
                1.0 if bus_type is BusType.SLACK else 0.0,
                1.0 if bus_type is BusType.PV else 0.0,
                1.0 if bus_type is BusType.PQ else 0.0,
                case.voltage_initial[index],
            ]
        )
    return np.array(rows, dtype=float)


def labels_from_result(
    result: LoadFlowResult, bus_ids: list[str]
) -> NDArray[np.float64]:
    """Return (buses, 2) physics labels ordered to match the case bus order."""

    by_id = {item.bus_id: item for item in result.bus_results}
    rows = []
    for bus_id in bus_ids:
        solved = by_id[bus_id]
        rows.append([solved.voltage_pu, np.radians(solved.angle_deg)])
    return np.array(rows, dtype=float)


def perturb_project(
    project: NetworkProject, rng: np.random.Generator
) -> NetworkProject:
    """Return an independent copy with randomly scaled loads and generation."""

    scenario = ProjectService.snapshot(project)
    for load in scenario.loads:
        load.active_power_mw *= rng.uniform(*LOAD_P_RANGE)
        load.reactive_power_mvar *= rng.uniform(*LOAD_Q_RANGE)
    for generator in scenario.generators:
        scaled = generator.active_power_mw * rng.uniform(*GENERATOR_P_RANGE)
        # Sampling is constrained to the equipment's declared operating
        # domain; invalid setpoints must not silently bias the accepted data.
        generator.active_power_mw = float(
            np.clip(scaled, generator.minimum_p_mw, generator.maximum_p_mw)
        )
    return scenario


def generate_dataset(
    project: NetworkProject,
    scenarios: int,
    seed: int,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> GNNDataset:
    """Create physics-labeled scenarios by repeatedly running Newton-Raphson."""

    base = ProjectService.snapshot(project)
    base_case = build_network_case(base)
    if len(base_case.bus_ids) < 2:
        raise ValueError(
            "The GNN experiment needs at least two in-service buses so the "
            "graph has a real edge to pass messages across."
        )
    rng = np.random.default_rng(seed)
    service = StudyService()
    feature_rows: list[NDArray[np.float64]] = []
    label_rows: list[NDArray[np.float64]] = []
    attempted = 0
    invalid = 0
    divergent = 0
    # Allow retries so a few divergent extreme scenarios cannot starve training.
    maximum_attempts = scenarios + max(10, scenarios // 2)
    while len(feature_rows) < scenarios and attempted < maximum_attempts:
        if cancelled and cancelled():
            raise GNNCancelled()
        attempted += 1
        scenario = perturb_project(base, rng)
        result = service.run_power_flow(
            scenario, PowerFlowMethod.NEWTON_RAPHSON, 1e-8, 40
        )
        if not result.converged:
            if result.status is StudyStatus.INVALID:
                invalid += 1
            else:
                divergent += 1
            continue
        feature_rows.append(scenario_features(scenario))
        label_rows.append(labels_from_result(result, base_case.bus_ids))
        if progress:
            progress(len(feature_rows), scenarios)
    if len(feature_rows) < 10:
        raise ValueError(
            "Fewer than 10 perturbed scenarios converged, so there is not "
            "enough physics-labeled data to train on. Check the model with "
            "Validate, then run a normal power flow first."
        )
    return GNNDataset(
        bus_ids=list(base_case.bus_ids),
        bus_names=list(base_case.bus_names),
        bus_types=list(base_case.bus_types),
        features=np.stack(feature_rows),
        labels=np.stack(label_rows),
        adjacency_normalized=normalized_adjacency(base_case.ybus),
        requested_scenarios=scenarios,
        attempted_scenarios=attempted,
        converged_scenarios=len(feature_rows),
        invalid_scenarios=invalid,
        divergent_scenarios=divergent,
    )
