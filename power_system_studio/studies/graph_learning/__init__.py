"""Educational graph-neural-network surrogate built on the physics solvers."""

from power_system_studio.studies.graph_learning.dataset import (
    FEATURE_NAMES,
    GNNCancelled,
    GNNDataset,
    generate_dataset,
)
from power_system_studio.studies.graph_learning.gnn import (
    GNNConfig,
    MessagePassingSurrogate,
    train_gnn_surrogate,
)
from power_system_studio.studies.graph_learning.report import (
    GNNBusPrediction,
    GNNTrainingReport,
)

__all__ = [
    "FEATURE_NAMES",
    "GNNCancelled",
    "GNNDataset",
    "generate_dataset",
    "GNNConfig",
    "MessagePassingSurrogate",
    "train_gnn_surrogate",
    "GNNBusPrediction",
    "GNNTrainingReport",
]
