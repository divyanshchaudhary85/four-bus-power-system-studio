# Changelog

All notable changes are recorded here. Versions follow semantic versioning.

## 0.4.1 — 2026-07-23

### Engineering correctness

- Enforce PV reactive-power limits only after the current AC solution has converged, preventing an initial angle guess from causing a false permanent PV-to-PQ conversion.
- Reject multiple electrical islands under the current single-slack formulation.
- Reject generators on PQ buses, conflicting voltage controllers on one PV bus, negative line resistance, and inverted external-grid limits.
- Recompute bus injections from the returned voltage state and withhold branch flow, loading, loss, and limit conclusions when an AC study has not converged.

### GNN Lab integrity

- Separate training, validation, and untouched test scenarios.
- Select the reported model checkpoint using validation loss and evaluate the test split only after training.
- Validate public GNN configuration values and reject non-finite training states.
- Use circular voltage-angle error and constrain sampled generator dispatch to declared limits.
- Discard stale results after an edit or project switch and prevent simultaneous power-flow/GNN jobs.

### Portfolio and release

- Add an original application icon, Windows CI, tagged-release automation, checksums, public contribution/security guidance, and third-party notices.
- Refresh the portfolio README, documentation map, source guide, GNN limitations, sample catalog, and quality audit.
- Add regression coverage for every correctness issue above.

## 0.4.0 — 2026-07-22

- Add the offline NumPy message-passing GNN Lab with physics-generated scenarios.
- Add multi-voltage graph-learning examples and educational graph representation.
- Add persistent light/dark themes, a grid component palette, original component symbols, parameter definitions, and first-principles result explanations.
- Add Newton–Raphson, Gauss–Seidel, and DC power-flow selection.

## 0.3.0 — 2026-07-21

- Add the graphical editor foundation, project JSON persistence, engineering validation, AC load flow, sample projects, tests, PyInstaller packaging, and Inno Setup definition.
