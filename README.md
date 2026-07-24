# Four Bus Power System Studio

Four Bus Power System Studio is an educational Windows desktop application for building and solving small balanced power-system networks. The deliberate four-bus ceiling keeps the data model, Y-bus, mismatch equations, Jacobian, and iteration history small enough to inspect end to end.

This repository currently delivers the Phase 1 foundation, the core Phase 2 AC solvers, an educational DC comparison, and an offline physics-supervised NumPy GNN experiment. Study results are calculated from the entered network; there are no hard-coded solver outputs.

Version 0.4.1 has passed an engineering review and 65 automated tests on Windows. See the [review record](docs/code_review.md) for corrected defects, evidence, and remaining limitations.

## Current working features

- PySide6 dock-based Windows interface with persistent light/dark themes, a grid component palette, one-line canvas, property editor, explorer, results, validation, and log panels.
- Original engineering icons for every draggable component, hover lessons, and live drag-over guidance showing the intended electrical connection and grid effect.
- Drag/drop creation of up to four buses; bus-connected source, generator, load, capacitor, and reactor placement.
- Line and transformer creation between two selected buses.
- Circuit breaker/disconnect models that remove a controlled branch when open.
- Move, grid snap, select, delete, zoom, property editing, undo, and redo.
- Versioned, human-readable JSON project save/open and recovery autosave.
- Engineering validation, connectivity checks, source/island checks, and actionable errors.
- Per-unit conversion, line pi models, complex off-nominal transformer tap stamps, and Y-bus viewer.
- Voltage presets from 0.208 kV through 765 kV, with validation that lines, transformers, and shunts use consistent terminal voltage levels.
- Polar Newton–Raphson AC, sequential Gauss–Seidel AC, and linear DC power flow choices with method-specific assumptions and iteration history.
- Analytical Jacobian, PV reactive limits, branch flows, loadings, losses, and voltage/overload annotation for the full AC methods.
- Background calculation worker with progress and cancellation.
- A plain-language definition beside every editable equipment parameter, plus deterministic offline “Explain This Study” content.
- A data-derived “What Happened?” narrative after every load flow that clearly separates calculated values from method assumptions.
- An original multi-voltage graph-learning sample and Graph Learning tab that map buses to nodes, branches to edges, measurements to features, and solved physics to labels. It is not proprietary Pravah code/data or a trained model.
- A GNN Lab tab that trains a small, fully inspectable NumPy message-passing neural network on Newton–Raphson-solved scenarios of the open project, with separate training/validation/untouched-test roles, a live validation curve, test metrics, and a plain-language explanation. No PyTorch dependency and no pretrained weights; see [docs/gnn_lab.md](docs/gnn_lab.md).
- A modern light/dark visual theme built from one shared design-token system, plus a quick-access toolbar.
- Two-, three-, and four-bus samples and automated numerical benchmark tests.

The Phase 1 canvas is deliberately practical rather than a final CAD editor. Copy/paste, measurement symbols, charting, state estimation, contingency, short circuit, and reports remain on the documented roadmap.

## Run on Windows

Python 3.12 is the supported build version. From PowerShell in this folder:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m power_system_studio
```

On a machine where `python` already resolves to Python 3.12, replace `py -3.12` with `python`.

## Run tests

```powershell
.venv\Scripts\python -m pytest
```

## Build the executable and installer

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_executable.ps1
powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1
```

The first command creates `dist\FourBusPowerSystemStudio\FourBusPowerSystemStudio.exe`. The second requires Inno Setup 6 and creates an installer under `dist\installer`.

## Documentation map

- [Architecture and design](docs/architecture.md)
- [Engineering equations and conventions](docs/equations.md)
- [Source-code navigation](docs/source_code_guide.md)
- [User manual](docs/user_manual.md)
- [Developer and packaging guide](docs/developer_guide.md)
- [Graph-learning teaching demo](docs/graph_learning_demo.md)
- [GNN Lab surrogate experiment](docs/gnn_lab.md)
- [Performance and quality audit](docs/performance_and_quality.md)
- [Engineering code review](docs/code_review.md)
- [Roadmap, incomplete items, and risks](docs/roadmap.md)
- [Project JSON Schema](docs/project_schema.json)
