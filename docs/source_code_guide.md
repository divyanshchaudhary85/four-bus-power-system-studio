# Source-code navigation guide

Use this map to trace engineering behavior without reading the UI first.

| Question | Start here |
|---|---|
| Where is Y-bus created? | `power_system_studio/studies/common/network_model.py`, `build_network_case`, `_line_stamp`, `_transformer_stamp` |
| Where are P and Q mismatches formed? | `power_system_studio/studies/load_flow/newton_raphson.py`, `solve` |
| How is the Jacobian assembled? | `power_system_studio/studies/load_flow/equations.py`, `build_jacobian` |
| Where is Gauss–Seidel implemented? | `power_system_studio/studies/load_flow/gauss_seidel.py` |
| Where is DC power flow implemented? | `power_system_studio/studies/dc_power_flow/solver.py` |
| How does a PV bus become PQ? | `power_system_studio/studies/load_flow/newton_raphson.py`, `_enforce_pv_reactive_limits` |
| How are line/transformer flows calculated? | `power_system_studio/studies/load_flow/branch_flows.py` |
| How does an open breaker change topology? | `power_system_studio/domain/project.py`, `active_branches`; then `services/topology_service.py` |
| Where are islands detected? | `power_system_studio/services/topology_service.py`, `islands` |
| What blocks an invalid study? | `power_system_studio/services/validation_service.py` |
| How does the worker communicate with Qt? | `power_system_studio/ui/study_worker.py` signals; consumers in `ui/main_window.py` |
| Where do component lessons and drag guidance come from? | `power_system_studio/ui/educational_content.py`; displayed by `ui/diagram/canvas.py` and `ui/main_window.py` |
| How is the post-study explanation generated? | `power_system_studio/services/education_service.py`, `explain_load_flow` |
| Where are the original engineering icons drawn? | `power_system_studio/ui/resources/component_icons.py` |
| Where are light and dark themes defined? | `power_system_studio/ui/theme.py` |
| Where are plain-language parameter definitions? | `power_system_studio/ui/parameter_help.py`; displayed by `ui/property_editor.py` |
| How is the graph-learning preview built? | `power_system_studio/services/graph_learning_service.py`; see `docs/graph_learning_demo.md` |
| Where are GNN scenarios and physics labels generated? | `power_system_studio/studies/graph_learning/dataset.py`, `generate_dataset` |
| How is message passing/backpropagation implemented? | `power_system_studio/studies/graph_learning/gnn.py`, `MessagePassingSurrogate` |
| How are train/validation/test roles separated? | `power_system_studio/studies/graph_learning/gnn.py`, `train_gnn_surrogate` |
| How does GNN training stay off the GUI thread? | `power_system_studio/ui/gnn_worker.py`; lifecycle and stale-result guards in `ui/gnn_lab.py` |
| How is a project saved safely? | `power_system_studio/persistence/project_serializer.py`, `save` |
| How is the executable created? | `packaging/power_system_studio.spec` and `packaging/build_executable.ps1` |

## Glossary of important classes

- `NetworkProject`: saved aggregate and owner of all equipment lists.
- `NetworkCase`: calculation snapshot with ordered buses, per-unit arrays, Y-bus, and branch stamps.
- `BranchStamp`: four terminal admittances used identically for Y-bus and terminal flows.
- `ValidationService`: study-specific gate producing actionable `ValidationIssue` records.
- `TopologyService`: active-branch adjacency and island source classification.
- `NewtonRaphsonSolver`: nonlinear iteration, Q-limit enforcement, diagnostics, and result assembly.
- `GaussSeidelSolver`: sequential nonlinear AC bus-voltage sweeps with the same limits/results contract.
- `DCPowerFlowSolver`: linear lossless active-power and angle comparison.
- `StudyService`: GUI-independent validated study facade.
- `DiagramView`: graphics editor only; it contains no power-flow equations.
- `LoadFlowWorker`: runs a snapshot on `QThread` and emits result/progress signals.
- `StudyNarrative`: deterministic student-facing interpretation derived from a solved `LoadFlowResult`.
- `ProjectSerializer`: stable JSON encoder/decoder and atomic file writer.
- `MessagePassingSurrogate`: inspectable NumPy graph network with hand-derived gradients.
- `GNNTrainWorker`: runs scenario solving/training on a snapshot and emits Qt-safe data signals.
- `GNNTrainingReport`: immutable-style experiment evidence consumed by the GNN Lab.

## Recommended reading order

1. `domain/equipment.py` and `domain/project.py`.
2. `studies/common/per_unit.py` and `network_model.py`.
3. `studies/load_flow/equations.py`, then `newton_raphson.py`, `gauss_seidel.py`, and `studies/dc_power_flow/solver.py`.
4. `services/validation_service.py` and `study_service.py`.
5. `studies/graph_learning/dataset.py`, `gnn.py`, and `report.py`.
6. `ui/study_worker.py`, `ui/gnn_worker.py`, `ui/diagram/canvas.py`, and `ui/main_window.py`.
7. Matching tests under `tests/unit` and `tests/integration`.
