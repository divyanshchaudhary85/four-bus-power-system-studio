# Contributing

Four Bus Power System Studio favors numerical correctness, readable equations, and student-facing explanations over feature volume.

## Local setup

Use 64-bit Python 3.12 on Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

Launch with:

```powershell
.venv\Scripts\python -m power_system_studio
```

## Change expectations

- Keep Qt out of `domain`, `services`, and `studies`.
- Put engineering equations beside the solver code and explain the sign/unit convention.
- Never add mocked study results to a production code path.
- Add a focused regression test for every numerical or persistence fix.
- Use actionable validation messages; identify the likely equipment and a remedy.
- Keep the four-bus product limit explicit even when an algorithm could scale further.
- Do not describe a same-topology ML experiment as general performance on unseen grids.

Before proposing a change, run:

```powershell
.venv\Scripts\python -m pytest --cov=power_system_studio --cov-report=term
```

For packaging changes, also run:

```powershell
.venv\Scripts\python packaging\generate_icon.py
powershell -ExecutionPolicy Bypass -File packaging\build_executable.ps1
```

## Pull requests

Describe the problem, engineering assumptions, files changed, equations affected, verification performed, and known limitations. Keep unrelated refactors separate from numerical changes so reviewers can trace cause and effect.
