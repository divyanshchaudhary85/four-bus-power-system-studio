# Version 0.4.1 user manual

## Build a network

1. Drag a **Bus** from Components to empty canvas space. The application refuses a fifth bus and explains the educational limit.
   Hover or select any palette item to read why the component exists, how it affects the grid, and what to watch for.
   While dragging over the canvas, a teaching card updates with the intended bus/branch connection and exact placement gesture.
2. Drag **External Grid**, **Generator**, **Load**, **Shunt Capacitor**, or **Shunt Reactor** near its intended bus. The closest bus becomes its connection.
3. Hold Ctrl and select exactly two bus bars. Drag a **Transmission Line** or **Transformer** to the canvas.
4. Select an item on the canvas or in Project Explorer. Edit fields in Properties and choose **Apply changes**.
   The third property column and detail card explain every parameter in plain language. Common voltage presets range from 0.208 kV through 765 kV, and a custom kV value can still be typed.
5. Drag bus bars to arrange the diagram. Positions snap to a 20-unit grid. The mouse wheel zooms.
6. To add a switch, select one branch and drop a breaker/disconnect. Set `Is Closed` in its property table. An open switch removes that controlled branch from topology.

## Validate and solve

1. Choose **Model > Validate Model** or click **Validate**.
2. Resolve red errors in the Validation tab. Each includes a cause and, where useful, a suggested action.
3. Choose a method: **AC Newton-Raphson** for the complete robust AC result, **AC Gauss-Seidel** for a slower educational sweep, or **DC Power Flow** for a fast active-power/angle approximation.
4. For an AC method, set tolerance and maximum iterations. The default tolerance is `1e-8 pu`.
5. Click **Run & Explain**. Editing remains responsive because the solver uses a background snapshot.
6. Inspect bus, branch, and iteration tabs. Red canvas/result text means a voltage or rating violation.
7. Open **What Happened?** to read a first-principles narrative generated from the actual result. For DC, it explicitly identifies assumed 1.0 pu voltage, omitted MVAr, and omitted losses.
8. Follow the suggested next experiment: change one input, rerun, and compare the new narrative.
9. Open **Graph Learning** to see a deterministic representation of buses as graph nodes, branches as edges, measurements as features, and solved values as physics labels.
10. Open **GNN Lab** to run the separate learned-surrogate experiment. It generates perturbed scenarios, solves every accepted label with Newton–Raphson, trains on one split, selects an epoch with a validation split, and evaluates an untouched test split once at the end.
11. Treat GNN metrics as fixed-topology, same-distribution interpolation evidence—not a replacement for power flow. Editing or opening another project clears the report so stale metrics cannot appear current.
12. Open **Results > View Y-bus Matrix** to inspect the complex AC network matrix.
13. Use **Help > Explain This Study** for the current result narrative or, before a run, the selected method and assumptions.

## Appearance and component grid

Choose **View > Appearance > Light** or **Dark**. The choice is remembered for the next launch. Components are displayed in a wrapping icon grid; hover or select one for its purpose, grid effect, placement instructions, and an experiment suggestion.

## Save and recover

Projects use the suffix `.psstudio.json` and remain human-readable. **File > Save** writes atomically. While a project is dirty, a recovery copy is refreshed every two minutes under `%LOCALAPPDATA%\FourBusPowerSystemStudio\Autosave`.

## Sign convention

- Enter load MW and MVAr as positive consumption.
- Enter generator MW as positive production.
- Enter capacitor/reactor MVAr as a positive nameplate magnitude. Capacitors become positive Q injection; reactors become negative Q injection.
- Branch terminal powers are positive when flowing from the named terminal into the branch.
