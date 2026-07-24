# Sample projects

| File | What to observe |
|---|---|
| `two_bus_source_load.psstudio.json` | Voltage drop, slack output, and I²R/I²X losses. |
| `three_bus_generator.psstudio.json` | PV voltage setpoint and generator/slack sharing. |
| `four_bus_meshed.psstudio.json` | Loop flows, loading, voltage profile, and total losses. |
| `four_bus_shunt_compensation.psstudio.json` | Change capacitor active steps and compare voltage/reactive flow/losses manually. |
| `four_bus_state_estimation.psstudio.json` | Measurement-rich case, including one intentionally bad voltage, ready for Phase 5. |
| `four_bus_contingency.psstudio.json` | Manually toggle branch service status to preview N-1 behavior before the automatic Phase 6 module. |
| `transformer_tap_control.psstudio.json` | Change the from-side tap and observe load-bus voltage. |
| `graph_learning_grid_demo.psstudio.json` | Follow a 230/115/33 kV network as nodes, edges, measured features, and physics-generated labels in the Graph Learning tab. This original teaching example is not proprietary Pravah material or a trained model. |
| `gnn_surrogate_demo.psstudio.json` | Train the offline NumPy GNN on a four-bus meshed network, compare the validation curve with the untouched test metrics, and inspect prediction error by bus. |
| `open_breaker_invalid.psstudio.json` | Actionable unsourced-island validation from an open breaker. |
