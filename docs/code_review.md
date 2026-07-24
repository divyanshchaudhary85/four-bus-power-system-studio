# Engineering code review — version 0.4.1

## Review scope

The review covered AC/DC load flow, per-unit conversion, Y-bus and branch stamps, validation/topology, the NumPy GNN experiment, background-worker boundaries, project persistence, packaging, public documentation, and portfolio privacy.

## Corrections made

| Area | Defect found | Correction and regression evidence |
|---|---|---|
| PV reactive limits | A poor initial angle could trigger a false irreversible PV-to-PQ conversion. | Limits are checked only after the current bus-type model converges; Newton and Gauss–Seidel initial-guess invariance tests were added. |
| Topology | A generator-only island could pass as “sourced” despite having no angle reference. | Multiple islands are an error under the current one-slack formulation. |
| Generator model | A generator on a PQ bus silently behaved like a zero-Q source; conflicting PV setpoints were order-dependent. | Both configurations now fail with actionable validation. |
| Passive branches | Negative line resistance could produce negative real losses. | Normal line models now reject negative resistance. |
| Failed studies | A failed last update could pair new voltages with stale P/Q and still report branch limits as “OK.” | P/Q is recomputed from the exact returned state; branch conclusions are withheld and last-iterate buses are labeled provisional. |
| GNN evaluation | The displayed epoch curve used the same split later advertised as held-out accuracy. | Training, validation, and test now have distinct roles; the validation-selected checkpoint sees the test split only at final evaluation. |
| GNN robustness | Invalid fractions could create empty splits and NaN metrics. | Configuration, gradients, weights, losses, and final errors are checked for valid finite values. |
| GNN lifecycle | Results from an old project or pre-edit snapshot could appear current. | Models are snapshotted before worker launch; stale signals/results are discarded and prior metrics are cleared. |
| Latency | Power flow and GNN training could compete for CPU simultaneously. | Each study disables the other's start action until its worker finishes. |
| Portfolio privacy | The first screenshot exposed a private workspace path. | Public screenshots exclude the private status bar and generated files ignore workspace-only metadata. |

## Verification

On Windows with Python 3.13.5:

- 65 automated tests pass.
- Configured non-UI coverage is 91%; UI packages are intentionally omitted from that percentage.
- Numerical tests include analytical Jacobian checks, finite-difference GNN gradient checks, Y-bus/branch equations, PV limits, topology, persistence, and two-/three-/four-bus regression cases.
- Windows CI repeats tests on Python 3.12 and 3.13 and performs a PyInstaller smoke build.

The exact test count can grow; the test command is the authoritative current result.

## Remaining limitations

- The included numerical cases are strong regression/analytical tests, but have not yet been published as an independent MATPOWER, pandapower, or textbook cross-validation study.
- External-grid P/Q limits are validated for ordering but source-specific post-solution dispatch/limit reporting is not yet implemented when generators share the slack bus.
- The trained GNN is an in-session teaching experiment; model weights/scalers are not yet persisted as a reusable inference artifact.
- GNN accuracy describes converged, fixed-topology scenarios drawn from the configured sampling distribution. It does not establish cross-topology or out-of-distribution performance.
- State estimation, automatic contingency ranking, compensation optimization, and balanced short circuit remain roadmap modules.
- The executable and installer remain unsigned until a release owner provides a Windows code-signing certificate.
