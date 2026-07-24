"""Numerical checks for the NumPy message-passing surrogate."""

from pathlib import Path

import numpy as np
import pytest

from power_system_studio.services.project_service import ProjectService
from power_system_studio.studies.graph_learning import (
    GNNBusPrediction,
    GNNCancelled,
    GNNConfig,
    MessagePassingSurrogate,
    generate_dataset,
    train_gnn_surrogate,
)
from power_system_studio.studies.graph_learning.dataset import (
    FEATURE_NAMES,
    normalized_adjacency,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture(scope="module")
def meshed_project():
    return ProjectService.load(EXAMPLES / "four_bus_meshed.psstudio.json")


def test_normalized_adjacency_is_symmetric_and_stable() -> None:
    ybus = np.array(
        [
            [complex(2.0, -8.0), complex(-1.0, 4.0), 0.0],
            [complex(-1.0, 4.0), complex(3.0, -9.0), complex(-2.0, 5.0)],
            [0.0, complex(-2.0, 5.0), complex(2.0, -5.0)],
        ]
    )
    a_hat = normalized_adjacency(ybus)
    assert a_hat.shape == (3, 3)
    assert np.allclose(a_hat, a_hat.T)
    # Spectral radius of the symmetric normalization stays at or below one.
    assert np.max(np.abs(np.linalg.eigvalsh(a_hat))) <= 1.0 + 1e-9
    # Buses 1 and 3 are not directly connected, so no direct message weight.
    assert a_hat[0, 2] == 0.0


def test_hand_derived_gradients_match_finite_differences() -> None:
    rng = np.random.default_rng(3)
    ybus = np.array(
        [
            [complex(2.0, -8.0), complex(-1.0, 4.0), complex(-1.0, 4.0)],
            [complex(-1.0, 4.0), complex(2.0, -8.0), complex(-1.0, 4.0)],
            [complex(-1.0, 4.0), complex(-1.0, 4.0), complex(2.0, -8.0)],
        ]
    )
    model = MessagePassingSurrogate(
        normalized_adjacency(ybus), feature_count=4, hidden_size=5, layers=2, rng=rng
    )
    features = rng.normal(size=(6, 3, 4))
    targets = rng.normal(size=(6, 3, 2))
    mask = np.ones_like(targets)
    mask[:, 0, :] = 0.0
    _, gradients = model.loss_and_gradients(features, targets, mask)
    parameters = model._parameters()
    step = 1e-6
    for parameter, gradient in zip(parameters, gradients):
        flat_index = np.unravel_index(
            rng.integers(parameter.size), parameter.shape
        )
        original = parameter[flat_index]
        parameter[flat_index] = original + step
        loss_plus, _ = model.loss_and_gradients(features, targets, mask)
        parameter[flat_index] = original - step
        loss_minus, _ = model.loss_and_gradients(features, targets, mask)
        parameter[flat_index] = original
        numeric = (loss_plus - loss_minus) / (2 * step)
        assert numeric == pytest.approx(gradient[flat_index], rel=1e-4, abs=1e-7)


def test_dataset_generation_labels_come_from_converged_physics(meshed_project) -> None:
    dataset = generate_dataset(meshed_project, scenarios=25, seed=11)
    assert dataset.features.shape[1:] == (4, len(FEATURE_NAMES))
    assert dataset.labels.shape[1:] == (4, 2)
    assert dataset.converged_scenarios >= 20
    assert (
        dataset.attempted_scenarios
        == dataset.converged_scenarios
        + dataset.invalid_scenarios
        + dataset.divergent_scenarios
    )
    assert dataset.features.shape[0] == dataset.labels.shape[0]
    # Voltage labels must be physically plausible per-unit magnitudes.
    assert np.all(dataset.labels[:, :, 0] > 0.7)
    assert np.all(dataset.labels[:, :, 0] < 1.3)


def test_training_learns_the_meshed_network(meshed_project) -> None:
    config = GNNConfig(scenarios=60, hidden_size=16, epochs=400, seed=7)
    report = train_gnn_surrogate(meshed_project, config)
    assert report.converged_scenarios >= 50
    assert (
        report.train_count + report.validation_count + report.test_count
        == report.converged_scenarios
    )
    assert 1 <= report.best_epoch <= config.epochs
    assert report.epochs_run == config.epochs
    assert not report.cancelled
    # Optimization must actually reduce the training loss.
    assert report.loss_history[-1][1] < report.loss_history[0][1] / 10
    # Held-out accuracy: loose bounds that still prove real learning.
    assert report.test_mae_v_pu < 0.02
    assert report.test_mae_angle_deg < 1.0
    assert len(report.base_case_predictions) == 4
    assert len(report.hardest_test_predictions) == 4
    # The base case must be compared against true Newton-Raphson physics.
    for prediction in report.base_case_predictions:
        assert 0.8 < prediction.actual_v_pu < 1.2

    repeat = train_gnn_surrogate(meshed_project, config)
    assert repeat.test_mae_v_pu == report.test_mae_v_pu


@pytest.mark.parametrize(
    "overrides",
    [
        {"scenarios": 9},
        {"hidden_size": 0},
        {"message_passing_layers": 0},
        {"epochs": 0},
        {"learning_rate": 0.0},
        {"learning_rate": float("nan")},
        {"validation_fraction": 0.0},
        {"test_fraction": 1.0},
        {"validation_fraction": 0.4, "test_fraction": 0.3},
    ],
)
def test_invalid_gnn_configuration_fails_actionably(overrides) -> None:
    with pytest.raises(ValueError):
        GNNConfig(**overrides)


def test_angle_error_uses_shortest_circular_distance() -> None:
    prediction = GNNBusPrediction(
        bus_id="b",
        bus_name="Bus",
        case_label="test",
        actual_v_pu=1.0,
        actual_angle_deg=179.0,
        predicted_v_pu=1.0,
        predicted_angle_deg=-179.0,
    )
    assert prediction.angle_error_deg == pytest.approx(2.0)


def test_cancel_before_first_epoch_does_not_return_random_surrogate(
    meshed_project,
) -> None:
    dataset_complete = False

    def progress(solved: int, total: int) -> None:
        nonlocal dataset_complete
        dataset_complete = solved == total

    with pytest.raises(GNNCancelled):
        train_gnn_surrogate(
            meshed_project,
            GNNConfig(scenarios=12, epochs=10),
            data_progress=progress,
            cancelled=lambda: dataset_complete,
        )
