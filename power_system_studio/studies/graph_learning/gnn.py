"""A small, fully inspectable message-passing neural network in NumPy.

The network is deliberately tiny so a student can read every equation:

    H0 = X                                  node features
    Hk = tanh(A_hat @ Hk-1 @ Wk + bk)       one message-passing layer
    Y  = HL @ Wout + bout                   per-node linear readout

A_hat is the symmetric-normalized admittance-weighted adjacency, so one layer
lets each bus combine its own features with its electrical neighbors, and L
layers let information travel L buses away. Gradients are derived by hand and
checked against finite differences in the unit tests. There is no PyTorch or
TensorFlow dependency; NumPy is enough for a four-bus grid.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math

import numpy as np
from numpy.typing import NDArray

from power_system_studio.domain.enums import BusType, PowerFlowMethod
from power_system_studio.domain.project import NetworkProject
from power_system_studio.services.project_service import ProjectService
from power_system_studio.services.study_service import StudyService
from power_system_studio.studies.graph_learning.dataset import (
    FEATURE_NAMES,
    GNNCancelled,
    GNNDataset,
    generate_dataset,
    labels_from_result,
    scenario_features,
)
from power_system_studio.studies.graph_learning.report import (
    GNNBusPrediction,
    GNNTrainingReport,
)


@dataclass(slots=True)
class GNNConfig:
    """User-adjustable experiment settings with safe classroom defaults."""

    scenarios: int = 120
    hidden_size: int = 16
    message_passing_layers: int = 2
    epochs: int = 600
    learning_rate: float = 0.01
    seed: int = 7
    validation_fraction: float = 0.15
    test_fraction: float = 0.15

    def __post_init__(self) -> None:
        """Reject configurations that would create empty or unstable splits."""

        if self.scenarios < 10:
            raise ValueError("At least 10 scenarios are required for the GNN experiment.")
        if self.hidden_size < 1:
            raise ValueError("The GNN needs at least one hidden unit.")
        if self.message_passing_layers < 1:
            raise ValueError("At least one message-passing layer is required.")
        if self.epochs < 1:
            raise ValueError("At least one training epoch is required.")
        if not math.isfinite(self.learning_rate) or self.learning_rate <= 0.0:
            raise ValueError("The learning rate must be a positive finite number.")
        for name, value in (
            ("validation_fraction", self.validation_fraction),
            ("test_fraction", self.test_fraction),
        ):
            if not math.isfinite(value) or not 0.0 < value < 1.0:
                raise ValueError(f"{name} must be between 0 and 1.")
        if self.validation_fraction + self.test_fraction > 0.6:
            raise ValueError(
                "Validation and test fractions may use at most 60% of the data "
                "so a useful training split remains."
            )


class MessagePassingSurrogate:
    """Graph network trained with full-batch Adam on standardized data."""

    def __init__(
        self,
        adjacency_normalized: NDArray[np.float64],
        feature_count: int,
        hidden_size: int,
        layers: int,
        outputs: int = 2,
        rng: np.random.Generator | None = None,
    ):
        if layers < 1:
            raise ValueError("At least one message-passing layer is required.")
        if hidden_size < 1 or feature_count < 1 or outputs < 1:
            raise ValueError("Feature, hidden, and output dimensions must be positive.")
        if (
            adjacency_normalized.ndim != 2
            or adjacency_normalized.shape[0] != adjacency_normalized.shape[1]
        ):
            raise ValueError("The normalized adjacency must be a square matrix.")
        if not np.all(np.isfinite(adjacency_normalized)):
            raise ValueError("The normalized adjacency contains a non-finite value.")
        rng = rng or np.random.default_rng(0)
        self.a_hat = adjacency_normalized
        sizes = [feature_count] + [hidden_size] * layers
        self.weights: list[NDArray[np.float64]] = []
        self.biases: list[NDArray[np.float64]] = []
        for fan_in, fan_out in zip(sizes[:-1], sizes[1:]):
            limit = np.sqrt(6.0 / (fan_in + fan_out))
            self.weights.append(rng.uniform(-limit, limit, size=(fan_in, fan_out)))
            self.biases.append(np.zeros(fan_out))
        limit = np.sqrt(6.0 / (hidden_size + outputs))
        self.readout_weight = rng.uniform(-limit, limit, size=(hidden_size, outputs))
        self.readout_bias = np.zeros(outputs)
        self._adam_state: list[tuple[NDArray, NDArray]] = []
        self._adam_step = 0

    def _parameters(self) -> list[NDArray[np.float64]]:
        return [*self.weights, *self.biases, self.readout_weight, self.readout_bias]

    def forward(
        self, features: NDArray[np.float64]
    ) -> tuple[NDArray[np.float64], list[NDArray[np.float64]], list[NDArray[np.float64]]]:
        """Return predictions plus per-layer caches used by backpropagation."""

        propagated: list[NDArray[np.float64]] = []
        activated: list[NDArray[np.float64]] = []
        hidden = features
        for weight, bias in zip(self.weights, self.biases):
            messages = np.einsum("ij,sjf->sif", self.a_hat, hidden)
            propagated.append(messages)
            hidden = np.tanh(messages @ weight + bias)
            activated.append(hidden)
        outputs = hidden @ self.readout_weight + self.readout_bias
        return outputs, propagated, activated

    def predict(self, features: NDArray[np.float64]) -> NDArray[np.float64]:
        outputs, _, _ = self.forward(features)
        return outputs

    def loss_and_gradients(
        self,
        features: NDArray[np.float64],
        targets: NDArray[np.float64],
        mask: NDArray[np.float64],
    ) -> tuple[float, list[NDArray[np.float64]]]:
        """Return masked mean-squared error and gradients for every parameter."""

        outputs, propagated, activated = self.forward(features)
        count = max(float(mask.sum()), 1.0)
        difference = (outputs - targets) * mask
        loss = float((difference**2).sum() / count)

        gradient_out = 2.0 * difference / count
        last_hidden = activated[-1]
        grad_readout_w = np.einsum("sni,snj->ij", last_hidden, gradient_out)
        grad_readout_b = gradient_out.sum(axis=(0, 1))
        grad_hidden = gradient_out @ self.readout_weight.T

        grad_weights: list[NDArray[np.float64]] = [None] * len(self.weights)
        grad_biases: list[NDArray[np.float64]] = [None] * len(self.biases)
        for layer in range(len(self.weights) - 1, -1, -1):
            grad_pre = grad_hidden * (1.0 - activated[layer] ** 2)
            grad_weights[layer] = np.einsum(
                "sni,snj->ij", propagated[layer], grad_pre
            )
            grad_biases[layer] = grad_pre.sum(axis=(0, 1))
            if layer > 0:
                grad_messages = grad_pre @ self.weights[layer].T
                grad_hidden = np.einsum("ji,sjf->sif", self.a_hat, grad_messages)
        return loss, [*grad_weights, *grad_biases, grad_readout_w, grad_readout_b]

    def adam_step(
        self,
        gradients: list[NDArray[np.float64]],
        learning_rate: float,
        beta1: float = 0.9,
        beta2: float = 0.999,
        epsilon: float = 1e-8,
    ) -> None:
        parameters = self._parameters()
        if not self._adam_state:
            self._adam_state = [
                (np.zeros_like(item), np.zeros_like(item)) for item in parameters
            ]
        self._adam_step += 1
        step = self._adam_step
        for parameter, gradient, (first, second) in zip(
            parameters, gradients, self._adam_state
        ):
            first *= beta1
            first += (1.0 - beta1) * gradient
            second *= beta2
            second += (1.0 - beta2) * gradient**2
            corrected_first = first / (1.0 - beta1**step)
            corrected_second = second / (1.0 - beta2**step)
            parameter -= learning_rate * corrected_first / (
                np.sqrt(corrected_second) + epsilon
            )


@dataclass(slots=True)
class _Standardizer:
    mean: NDArray[np.float64]
    std: NDArray[np.float64]

    @classmethod
    def fit(cls, values: NDArray[np.float64]) -> "_Standardizer":
        mean = values.mean(axis=(0, 1))
        std = np.maximum(values.std(axis=(0, 1)), 1e-6)
        return cls(mean, std)

    def apply(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        return (values - self.mean) / self.std

    def invert(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        return values * self.std + self.mean


def _bus_predictions(
    dataset: GNNDataset,
    case_label: str,
    actual: NDArray[np.float64],
    predicted: NDArray[np.float64],
) -> list[GNNBusPrediction]:
    rows = []
    for index, (bus_id, bus_name) in enumerate(
        zip(dataset.bus_ids, dataset.bus_names)
    ):
        rows.append(
            GNNBusPrediction(
                bus_id=bus_id,
                bus_name=bus_name,
                case_label=case_label,
                actual_v_pu=float(actual[index, 0]),
                actual_angle_deg=float(np.degrees(actual[index, 1])),
                predicted_v_pu=float(predicted[index, 0]),
                predicted_angle_deg=float(np.degrees(predicted[index, 1])),
            )
        )
    return rows


def train_gnn_surrogate(
    project: NetworkProject,
    config: GNNConfig | None = None,
    data_progress: Callable[[int, int], None] | None = None,
    epoch_progress: Callable[[int, float, float], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> GNNTrainingReport:
    """Run the complete experiment: sample, solve, train, and evaluate.

    The split has three distinct jobs: training updates weights, validation
    selects the best epoch, and the untouched test split is evaluated once
    after training. Cancellation during data generation (or before the first
    epoch) raises :class:`GNNCancelled`; later cancellation returns a partial
    report flagged ``cancelled=True``.
    """

    config = config or GNNConfig()
    dataset = generate_dataset(
        project, config.scenarios, config.seed, data_progress, cancelled
    )
    # Keep scenario sampling independent from split/weight randomness even
    # when a classroom experiment reuses the same visible seed.
    rng = np.random.default_rng(np.random.SeedSequence([config.seed, 1]))
    order = rng.permutation(dataset.features.shape[0])
    test_count = max(2, int(round(len(order) * config.test_fraction)))
    validation_count = max(
        2, int(round(len(order) * config.validation_fraction))
    )
    if test_count + validation_count >= len(order):
        raise ValueError(
            "The converged dataset is too small for separate training, "
            "validation, and test splits. Generate more scenarios."
        )
    test_indices = order[:test_count]
    validation_indices = order[test_count : test_count + validation_count]
    train_indices = order[test_count + validation_count :]

    features = _Standardizer.fit(dataset.features[train_indices])
    labels = _Standardizer.fit(dataset.labels[train_indices])
    train_x = features.apply(dataset.features[train_indices])
    train_y = labels.apply(dataset.labels[train_indices])
    validation_x = features.apply(dataset.features[validation_indices])
    validation_y = labels.apply(dataset.labels[validation_indices])
    test_x = features.apply(dataset.features[test_indices])
    test_y = labels.apply(dataset.labels[test_indices])

    # The slack bus voltage and angle are boundary conditions the operator
    # already knows, so they are excluded from the loss and the metrics.
    node_mask = np.array(
        [0.0 if item is BusType.SLACK else 1.0 for item in dataset.bus_types]
    )
    mask = np.broadcast_to(node_mask[None, :, None], train_y.shape).copy()
    validation_mask = np.broadcast_to(
        node_mask[None, :, None], validation_y.shape
    ).copy()
    test_mask = np.broadcast_to(node_mask[None, :, None], test_y.shape).copy()

    model = MessagePassingSurrogate(
        dataset.adjacency_normalized,
        dataset.features.shape[2],
        config.hidden_size,
        config.message_passing_layers,
        rng=rng,
    )

    history: list[tuple[int, float, float]] = []
    record_every = max(1, config.epochs // 240)
    was_cancelled = False
    epochs_run = 0
    best_epoch = 0
    best_validation_loss = float("inf")
    best_parameters: list[NDArray[np.float64]] | None = None

    def masked_loss(
        outputs: NDArray[np.float64],
        targets: NDArray[np.float64],
        split_mask: NDArray[np.float64],
    ) -> float:
        value = float(
            ((((outputs - targets) * split_mask) ** 2).sum())
            / max(float(split_mask.sum()), 1.0)
        )
        if not math.isfinite(value):
            raise ValueError(
                "GNN training produced a non-finite loss. Reduce the learning "
                "rate or simplify the network and try again."
            )
        return value

    for epoch in range(1, config.epochs + 1):
        if cancelled and cancelled():
            was_cancelled = True
            break
        _, gradients = model.loss_and_gradients(train_x, train_y, mask)
        if not all(np.all(np.isfinite(item)) for item in gradients):
            raise ValueError(
                "GNN gradients became non-finite. Reduce the learning rate "
                "or simplify the network and try again."
            )
        model.adam_step(gradients, config.learning_rate)
        if not all(np.all(np.isfinite(item)) for item in model._parameters()):
            raise ValueError(
                "GNN weights became non-finite. Reduce the learning rate "
                "or simplify the network and try again."
            )
        epochs_run = epoch
        if epoch % record_every == 0 or epoch in (1, config.epochs):
            # Record both curves after the same optimizer update. The
            # validation split may select a checkpoint; the test split is not
            # inspected here.
            train_loss = masked_loss(model.predict(train_x), train_y, mask)
            validation_loss = masked_loss(
                model.predict(validation_x), validation_y, validation_mask
            )
            history.append((epoch, train_loss, validation_loss))
            if validation_loss < best_validation_loss:
                best_validation_loss = validation_loss
                best_epoch = epoch
                best_parameters = [item.copy() for item in model._parameters()]
            if epoch_progress:
                epoch_progress(epoch, train_loss, validation_loss)

    if was_cancelled and epochs_run == 0:
        raise GNNCancelled()
    if best_parameters is None:
        raise ValueError("GNN training did not produce a valid checkpoint.")
    for parameter, best in zip(model._parameters(), best_parameters):
        parameter[...] = best

    # Evaluate the untouched test split exactly once, after restoring the
    # validation-selected checkpoint, and convert back to engineering units.
    test_predicted = labels.invert(model.predict(test_x))
    test_actual = dataset.labels[test_indices]
    active = node_mask > 0.0
    v_errors = np.abs(test_predicted[:, active, 0] - test_actual[:, active, 0])
    angle_delta = (
        test_predicted[:, active, 1] - test_actual[:, active, 1] + np.pi
    ) % (2.0 * np.pi) - np.pi
    angle_errors_deg = np.degrees(np.abs(angle_delta))
    if not np.all(np.isfinite(v_errors)) or not np.all(
        np.isfinite(angle_errors_deg)
    ):
        raise ValueError("GNN evaluation produced a non-finite prediction.")
    hardest = int(np.argmax(v_errors.max(axis=1)))

    # Compare against Newton-Raphson on the untouched base case as well.
    base = ProjectService.snapshot(project)
    base_result = StudyService().run_power_flow(
        base, PowerFlowMethod.NEWTON_RAPHSON, 1e-8, 40
    )
    base_predictions: list[GNNBusPrediction] = []
    messages: list[str] = []
    if base_result.converged:
        base_actual = labels_from_result(base_result, dataset.bus_ids)
        base_features = features.apply(scenario_features(base)[None, :, :])
        base_predicted = labels.invert(model.predict(base_features))[0]
        base_predictions = _bus_predictions(
            dataset, "Training snapshot", base_actual, base_predicted
        )
    else:
        messages.append(
            "The unmodified base case did not converge, so the base-case "
            "comparison is unavailable."
        )

    slack_name = next(
        (
            name
            for name, bus_type in zip(dataset.bus_names, dataset.bus_types)
            if bus_type is BusType.SLACK
        ),
        "",
    )
    if was_cancelled:
        messages.append(
            f"Training was cancelled after {epochs_run} of {config.epochs} "
            "epochs; the report reflects the partially trained network."
        )
    if dataset.divergent_scenarios:
        messages.append(
            f"{dataset.divergent_scenarios} sampled scenario(s) did not "
            "converge in Newton-Raphson "
            "and were discarded rather than fabricated."
        )
    if dataset.invalid_scenarios:
        messages.append(
            f"{dataset.invalid_scenarios} sampled scenario(s) failed model "
            "validation and were excluded from the dataset."
        )
    messages.append(
        "Accuracy applies only to converged scenarios sampled on this fixed "
        "topology; it is not evidence of out-of-distribution performance."
    )

    return GNNTrainingReport(
        requested_scenarios=config.scenarios,
        attempted_scenarios=dataset.attempted_scenarios,
        converged_scenarios=dataset.converged_scenarios,
        invalid_scenarios=dataset.invalid_scenarios,
        divergent_scenarios=dataset.divergent_scenarios,
        train_count=len(train_indices),
        validation_count=len(validation_indices),
        test_count=len(test_indices),
        epochs_requested=config.epochs,
        epochs_run=epochs_run,
        hidden_size=config.hidden_size,
        message_passing_layers=config.message_passing_layers,
        learning_rate=config.learning_rate,
        seed=config.seed,
        best_epoch=best_epoch,
        loss_history=history,
        test_mae_v_pu=float(v_errors.mean()),
        test_mae_angle_deg=float(angle_errors_deg.mean()),
        test_max_error_v_pu=float(v_errors.max()),
        test_max_error_angle_deg=float(angle_errors_deg.max()),
        base_case_predictions=base_predictions,
        hardest_test_predictions=_bus_predictions(
            dataset,
            "Largest test |V| error",
            test_actual[hardest],
            test_predicted[hardest],
        ),
        bus_names=list(dataset.bus_names),
        slack_bus_name=slack_name,
        adjacency_normalized=dataset.adjacency_normalized.tolist(),
        feature_names=FEATURE_NAMES,
        cancelled=was_cancelled,
        messages=messages,
    )
