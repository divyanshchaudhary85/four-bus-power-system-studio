# Graph-learning teaching demo

## Purpose and provenance

Pravah's public website describes topology-aware **grid modelling using graph neural networks**, including learning how conditions propagate through a network with incomplete or noisy measurements. PowerGraph, published in the NeurIPS 2024 Datasets and Benchmarks track, likewise presents graph datasets for power flow, optimal power flow, and cascading-failure tasks.

This application uses those public ideas only as educational motivation. `examples/graph_learning_grid_demo.psstudio.json` and `services/graph_learning_service.py` are original project material. They contain no Pravah data, source code, user-interface design, trained weights, or inferred proprietary behavior. The application does not claim to reproduce Pravah.

Sources:

- [Pravah public product overview](https://www.pravah.com/)
- [PowerGraph: A power grid benchmark dataset for graph neural networks](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c7caf017cbbca1f4b368ffdc7bb8f319-Abstract-Datasets_and_Benchmarks_Track.html)

## How to use it

1. Open **File > Open Sample > Multi-Voltage Graph-Learning Demo**.
2. Notice the three voltage levels: 230 kV, 115 kV, and 33 kV. Transformers—not lines—cross between voltage levels.
3. Open the **Graph Learning** output tab. The live tables show buses as nodes and lines/transformers as edges.
4. Select **AC Newton-Raphson** and run power flow. Solved voltage, angle, flow, and loading values now appear as physics-generated labels.
5. Change one load, capacitor step, generator setpoint, or branch status and run again. In a real data-generation pipeline, each variation would be one graph/scenario.

## Feature/label design

Node inputs include nominal voltage, bus type, local load, scheduled generation, and available measurement count. Edge inputs include equipment type, impedance, charging/tap/phase data, rating, and measurement count. The present solver can supply voltage magnitude/angle and branch flow/loading labels.

The **Graph Learning** tab is a deterministic representation and teaching aid, not a trained model. The separate **GNN Lab** now implements the supervised experiment: it samples operating scenarios, labels them with Newton–Raphson, and splits by scenario into train/validation/test data. Learned outputs remain advisory and must always be checked against physical balance and engineering limits.

## Files to inspect

- `examples/graph_learning_grid_demo.psstudio.json`: readable multi-voltage input graph.
- `power_system_studio/services/graph_learning_service.py`: deterministic node/edge feature preview.
- `power_system_studio/ui/main_window.py`: Graph Learning tab integration.
- `power_system_studio/studies/graph_learning/`: dataset generation, NumPy message passing, and structured reports.
- `power_system_studio/ui/gnn_lab.py` and `ui/gnn_worker.py`: background training and honest result presentation.
- `tests/integration/test_graph_learning_demo.py`: validation, convergence, and explanation regression test.
