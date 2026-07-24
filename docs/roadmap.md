# Phased implementation plan, risks, and current limitations

## Phase status

### Phase 1 — Foundation (working)

- Repository/package structure, typed domain models, four-bus guard.
- Versioned JSON save/open and recovery copy.
- Docked Windows interface, basic one-line editor, properties, topology switches.
- Validation framework, connectivity, islands, and actionable findings.

Remaining polish: copy/paste, text labels, multi-select property operations, switch graphics, drag-created explicit terminals, and recovery prompt. Light/dark themes, a grid palette, original symbols, and contextual component help are working.

### Phase 2 — Load-flow engine (working core)

- Per-unit conversion, Y-bus, full polar Newton–Raphson, sequential Gauss–Seidel, and linear DC power flow.
- PV reactive-limit conversion, terminal flows, losses, loading, result records.
- Iteration log, Y-bus viewer, benchmark tests.

Remaining: Jacobian/mismatch viewers, active ZIP model, multiple generators per PV bus with explicit Q sharing, and fast decoupled option.

### Graph learning — working educational experiment

- Deterministic graph preview plus an offline NumPy message-passing surrogate.
- Physics-labeled scenario generation with separate train, validation, and test roles.
- Live learning curve, test metrics, snapshot/test bus comparisons, cancellation, and stale-result protection.

Remaining: persist a topology-fingerprinted model/scaler bundle for reusable inference, add out-of-distribution evaluation, and construct adjacency directly from per-branch couplings for unusual parallel phase-shifting branches.

### Phase 3 — One-line diagram

Refine terminals/connections, copy/paste, complete symbols and measurements, breaker visualization, result direction arrows, chart dock, full command-based undo/redo, printable diagram.

### Phase 4 — Shunt and scenario studies

Base/modified scenario manager, switched steps, target-voltage and target-power-factor estimates, sensitivity analysis, comparison tables and charts.

### Phase 5 — State estimation

Measurement functions/Jacobian, weighted least squares, rank/conditioning observability checks, residual covariance and normalized residuals, largest-normalized-residual bad-data loop, synthetic measurements and noise controls.

### Phase 6 — Additional studies

N-1 line/transformer/generator/shunt contingencies with islands/unserved load/severity, then documented simplified balanced three-phase short circuit. DC power flow is already available as an educational comparison.

### Phase 7 — Packaging and documentation

Final icon/branding, signed executable/installer, HTML/PDF reports and CSV, complete samples, end-user manual, clean-machine installer qualification.

## Key technical risks and mitigations

| Risk | Mitigation |
|---|---|
| Divergence or singular Jacobian for weak systems | Pre-study topology/parameter checks, explicit `solve` failure, mismatch trace, voltage sanity checks, actionable messages. |
| Incorrect per-unit bases across transformers | One conversion module, nameplate-to-system-base formula, terminal bus voltage bases, focused tests. |
| PV/PQ switching oscillation or ambiguous Q sharing | Enforce limits only on a solved state and use a one-way clamp; matching multi-controller setpoints are required, but generator-level Q allocation remains future work. |
| State-estimation false confidence | Rank/conditioning/redundancy checks must gate valid status; residual statistics tested on observable and non-observable benchmarks. |
| UI/model races | Worker receives a deep copy and emits result records; it never receives a widget. |
| Diagram connections drift from electrical model | Persistent IDs are authoritative; positions are metadata only; validation checks every reference. |
| JSON evolution breaks old projects | Explicit schema version and future migration functions; reject only files newer than supported. |
| PyInstaller Qt plugin/DLL failures | Checked-in spec, clean 3.12 build, onedir output, clean-machine smoke test. |
| Unsigned Windows binaries trigger warnings | Sign executable and installer in the release process. |
| Educational explanations become inconsistent | Generate “Why?” text from result values and deterministic engineering rules, not free text or an online service. |

## Technical debt at this milestone

- Diagram moves are persisted but are not yet individual undo commands.
- Property validation occurs at Apply/study time rather than through dedicated per-equipment dialogs.
- CSV/PDF/HTML exports and persistent calculation-result archives are not implemented.
- The UI exposes line ohm entry, but dedicated unit-aware editors and display conversion are future work.
- The executable has an original `.ico` asset; clean-machine installer qualification and code signing still wait for Phase 7.
- Source-specific external-grid output/limit reporting remains incomplete when a generator shares the slack bus.
- GNN weights and scalers are not yet stored as a reusable inference artifact.
