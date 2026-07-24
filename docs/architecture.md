# Architecture proposal and design decisions

## Proposal

The application uses a layered desktop architecture with dependency direction toward a Qt-free engineering core:

1. `ui` renders and edits models and displays immutable study results.
2. `services` validates, snapshots, converts, invokes studies, and manages projects.
3. `domain` defines equipment, projects, validation findings, and result records.
4. `studies` contains per-unit conversion, network matrices, equations, solvers, and post-processing.
5. `persistence` owns the versioned JSON boundary.
6. Packaging scripts create the executable and installer without changing application logic.

The GNN Lab follows the same boundary: it receives a deep project snapshot,
generates labels through `StudyService`, trains in a worker thread, and returns a
plain `GNNTrainingReport`. It never treats learned output as authoritative model data.

The maximum of four buses is enforced when a bus is added and checked again before a study. It is a product constraint, not a numerical limitation hidden inside the matrix code.

## Major design decisions

| Decision | Reason |
|---|---|
| Python 3.12, PySide6, NumPy | Matches the requested stack; NumPy is sufficient and transparent for dense matrices no larger than 4×4. |
| Dataclasses with `slots=True` | Typed, readable models with low ceremony and explicit JSON decoding. |
| Domain stores MW/MVAr/kV; study case stores per unit | Makes saved files and property editing engineering-friendly while keeping equations consistent. |
| IDs are persistent; names are editable | Electrical references survive equipment renaming. |
| A switch controls a branch by ID | An open ideal switch cleanly removes the branch stamp instead of introducing an artificial near-zero impedance. |
| Transformer tap is on the from side | Gives a single documented admittance stamp and predictable phase-shift sign. |
| Newton–Raphson, Gauss–Seidel, and DC choices | Provide a robust full AC default, an inspectable sequential AC method, and a clearly limited linear comparison. |
| Persistent Qt palette themes | One theme boundary keeps widgets and diagram colors readable in both light and dark modes. |
| Graph-learning view is derived, not authoritative | Node/edge features and labels come from domain/result records; the physics solver remains the source of truth. |
| Train/validation/test scenarios have distinct roles | Training updates weights, validation chooses a checkpoint, and the test split is evaluated only after the run. |
| `numpy.linalg.solve`, never an explicit inverse | More stable and directly expresses the Newton correction solve. |
| Deep-copied study snapshot | A worker cannot race with edits or touch Qt objects. |
| Explicit JSON decoder | Saved files cannot request arbitrary Python class construction. |
| Result records separate from model | Results are reproducible outputs and do not contaminate equipment inputs. |

SciPy is intentionally deferred: no Phase 1/2 operation needs sparse factorization at four buses. It can be added for optimization, estimation statistics, or larger educational extensions without changing the domain/UI boundaries.

## Folder structure

```text
power_system_studio/
├── app/                 # startup, constants, QApplication factory
├── domain/              # equipment, aggregate project, findings, results
├── persistence/         # explicit versioned JSON serializer
├── services/            # project, topology, validation, study orchestration
├── studies/
│   ├── common/          # per-unit formulas and calculation-ready network
│   ├── load_flow/       # equations, AC solvers, branch post-processing
│   └── dc_power_flow/   # linear active-power/angle approximation
└── ui/
    ├── diagram/         # palette and Qt Graphics View one-line editor
    ├── main_window.py   # dock layout and user workflows
    ├── property_editor.py
    └── study_worker.py
examples/                # readable sample project files
tests/                   # unit and integration benchmarks
docs/                    # architecture, equations, schema, guides, roadmap
packaging/               # PyInstaller and Inno Setup definitions
```

## Domain-class design

`NetworkProject` is the aggregate root. It owns typed lists of `Bus`, `ExternalGrid`, `Generator`, `Line`, `Transformer`, `Load`, `Shunt`, `Switch`, and `Measurement`, plus Qt-free `DiagramPosition` records.

- A `Bus` establishes voltage base, bus type, starting state, and limits.
- `ExternalGrid` establishes slack voltage and angle.
- `Generator` contributes scheduled P and, at a PV bus, controls voltage subject to Q limits.
- `Load` is a constant-power withdrawal in this phase; its ZIP percentages preserve the extension seam.
- `Shunt` returns a signed active-step MVAr injection.
- `Line` is a positive-sequence pi model in per unit or ohm/Siemens.
- `Transformer` is a series impedance with a complex off-nominal tap.
- `Switch` includes service/normal/actual state and controls a branch ID.
- `Measurement` already captures value, standard deviation, target, direction, and rejection state for Phase 5.
- `LoadFlowResult` contains bus, branch, iteration, diagnostic, and matrix outputs.

## Data flow

```mermaid
flowchart LR
    UI["Qt editor"] --> Project["NetworkProject"]
    Project --> Validator["ValidationService"]
    Project --> JSON["Versioned JSON"]
    Validator --> Snapshot["Deep-copied snapshot"]
    Snapshot --> Case["Per-unit NetworkCase"]
    Case --> Solver["Selected AC or DC solver"]
    Solver --> Result["LoadFlowResult"]
    Result --> Tables["Tables / log"]
    Result --> Canvas["Diagram annotations"]
```

## GNN experiment flow

```mermaid
flowchart LR
    Canvas["Editable project"] --> Snapshot["Deep snapshot"]
    Snapshot --> Scenarios["Perturb loads and bounded generator P"]
    Scenarios --> NR["Newton-Raphson labels"]
    NR --> Split["Train / validation / untouched test"]
    Split --> Train["NumPy message passing + Adam"]
    Train --> Checkpoint["Best validation checkpoint"]
    Checkpoint --> Test["One final test evaluation"]
    Test --> Report["GNNTrainingReport"]
    Report --> Lab["Qt GNN Lab"]
```

An edit or project switch invalidates the active run, cancels it where possible,
and ignores late worker signals. Power flow and GNN training are mutually exclusive
to avoid CPU contention.

## Calculation flow

```mermaid
flowchart TD
    A["Validate references, limits, topology"] --> B["Snapshot project"]
    B --> C["Choose active buses and branches"]
    C --> D["Convert impedances and powers to per unit"]
    D --> E["Stamp Y-bus"]
    E --> F["Initialize |V| and angle"]
    F --> G["Calculate P and Q from V and Y"]
    G --> H["Enforce PV Q limits"]
    H --> I["Build mismatch vector"]
    I --> J{"Within tolerance?"}
    J -- No --> K["Assemble analytical Jacobian"]
    K --> L["Solve J Δx = mismatch"]
    L --> G
    J -- Yes --> M["Calculate terminal flows, loadings, losses"]
    M --> N["Return structured result and diagnostics"]
```

## UI wireframe

```text
┌──────────────────────── File Edit View Model Studies Results Tools Help ───────┐
│ Component palette │          one-line diagram canvas          │ Properties     │
│ / project explorer│      buses, symbols, branches, results    │ typed fields   │
│                   │                                            │ Apply changes  │
├───────────────────┴────────────────────────────────────────────┴────────────────┤
│ tolerance | max iterations | Validate | Run | Cancel | progress                │
│ [Bus results] [Branch results] [Iterations] [Validation] [Calculation log]     │
├─────────────────────────────────────────────────────────────────────────────────┤
│ project/path/bus count                              study state | solver state  │
└─────────────────────────────────────────────────────────────────────────────────┘
```
