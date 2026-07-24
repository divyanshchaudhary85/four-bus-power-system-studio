"""Structured outputs of a GNN surrogate experiment consumed by UI and tests."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class GNNBusPrediction:
    """One bus compared between the physics solver and the trained surrogate."""

    bus_id: str
    bus_name: str
    case_label: str
    actual_v_pu: float
    actual_angle_deg: float
    predicted_v_pu: float
    predicted_angle_deg: float

    @property
    def v_error_pu(self) -> float:
        return abs(self.predicted_v_pu - self.actual_v_pu)

    @property
    def angle_error_deg(self) -> float:
        # Voltage angle is circular: +179° and -179° are 2°, not 358°, apart.
        difference = self.predicted_angle_deg - self.actual_angle_deg
        return abs((difference + 180.0) % 360.0 - 180.0)


@dataclass(slots=True)
class GNNTrainingReport:
    """Everything the GNN Lab needs to display one honest experiment."""

    requested_scenarios: int
    attempted_scenarios: int
    converged_scenarios: int
    invalid_scenarios: int
    divergent_scenarios: int
    train_count: int
    validation_count: int
    test_count: int
    epochs_requested: int
    epochs_run: int
    hidden_size: int
    message_passing_layers: int
    learning_rate: float
    seed: int
    best_epoch: int
    # (epoch, train loss, validation loss) in standardized label space.
    loss_history: list[tuple[int, float, float]] = field(default_factory=list)
    test_mae_v_pu: float = 0.0
    test_mae_angle_deg: float = 0.0
    test_max_error_v_pu: float = 0.0
    test_max_error_angle_deg: float = 0.0
    base_case_predictions: list[GNNBusPrediction] = field(default_factory=list)
    hardest_test_predictions: list[GNNBusPrediction] = field(default_factory=list)
    bus_names: list[str] = field(default_factory=list)
    slack_bus_name: str = ""
    # Normalized message-passing weights actually used by the network.
    adjacency_normalized: list[list[float]] = field(default_factory=list)
    feature_names: tuple[str, ...] = ()
    cancelled: bool = False
    messages: list[str] = field(default_factory=list)
