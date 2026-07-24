# Performance and quality audit — version 0.4.1

## Scope

This audit covers the AC/DC study service, GNN scenario/training pipeline, project and worker lifecycle, engineering validation, packaging metadata, and the automated test suite. UI packages are deliberately omitted from the configured coverage percentage; selected UI lifecycles still have offscreen integration tests.

## Reproducible latency sample

Run:

```powershell
.venv\Scripts\python tools\benchmark.py
```

The checked-in script performs warm-ups and reports median and 95th-percentile elapsed time. A July 23, 2026 run on Windows 11, Python 3.13.5, NumPy 2.5.1, and an AMD64 Family 25 Model 116 processor produced:

| Operation | Runs | Median | p95 |
|---|---:|---:|---:|
| Complete four-bus Newton–Raphson study service | 500 | 0.634 ms | 0.927 ms |
| Default 120-scenario / 600-epoch GNN experiment | 5 | 430.318 ms | 473.526 ms |

These are development-machine measurements, not hardware guarantees. The UI runs either study on a worker thread and now prevents both CPU-bound jobs from running at the same time.

## Correctness and lifecycle repairs

- PV Q limits are evaluated on a converged state, so an arbitrary initial angle cannot force a false PV-to-PQ conversion.
- The single-slack formulation rejects multiple islands, including a generator-only island without an angle reference.
- Generator/PQ mismatches, conflicting voltage controllers, negative line resistance, and inverted grid limits fail validation with suggested remedies.
- Nonconverged AC results recompute P/Q from the exact last voltage state and withhold branch losses, loadings, and limit conclusions.
- GNN training, validation, and test scenarios have distinct purposes; the validation-selected checkpoint reaches the test split only at final evaluation.
- Invalid GNN settings and non-finite gradients, weights, losses, or predictions fail with actionable messages instead of returning NaN metrics.
- Project changes and edits clear GNN metrics, cancel an active stale run, and ignore late results from its old snapshot.
- Application and packaging versions are covered by a consistency test.

## Regression evidence

The current suite passes on Windows and covers 91% of the configured non-UI code. It includes:

- per-unit and base conversion;
- line/transformer Y-bus stamps;
- power injections, mismatch, analytical Newton Jacobian, branch flows, and losses;
- Newton–Raphson, Gauss–Seidel, DC comparison, PV limits, topology, and validation;
- project JSON round trips;
- graph representation, NumPy GNN backpropagation finite differences, data splitting, metrics, cancellation, and invalid settings;
- light/dark theme switching, palette layout, custom voltage entry, and GNN stale-result clearing.

Run the same checks with:

```powershell
.venv\Scripts\python -m pytest --cov=power_system_studio --cov-report=term
```

Windows CI repeats the suite on Python 3.12 and 3.13 and performs a PyInstaller smoke build.

## Interpretation limits

The numerical suite contains analytical and regression cases, not a published independent cross-validation against MATPOWER, pandapower, or a cited textbook dataset. The GNN test metrics cover converged scenarios sampled from one fixed topology and distribution. Both limitations are stated publicly rather than converted into broader claims.
