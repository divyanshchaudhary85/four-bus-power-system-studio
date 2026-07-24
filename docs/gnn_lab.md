# GNN Lab — an inspectable graph-neural-network surrogate

The GNN Lab tab (Studies and Output dock) trains a small graph neural network on the
network currently open on the canvas. It is an original, fully offline teaching feature:
there is no pretrained model, no external service, and no hidden data. Every label the
network learns from is produced live by this application's own Newton–Raphson solver.

## What the experiment does

1. **Sample.** Loads (P and Q) and generator P setpoints are randomly scaled
   (roughly 55–135 % for loads, 75–125 % for generation) to create many plausible
   operating scenarios of the same topology.
2. **Solve.** Each scenario is solved with the real AC Newton–Raphson solver.
   Converged solutions become physics labels; divergent scenarios are discarded, never
   fabricated.
3. **Learn.** Buses become graph nodes and branches become edges weighted by Y-bus
   admittance magnitude, normalized like a graph convolution
   (`A_hat = D^-1/2 (A + I) D^-1/2`). Each message-passing layer computes
   `H_k = tanh(A_hat · H_(k-1) · W_k + b_k)`, so one layer mixes each bus with its direct
   electrical neighbors and `L` layers let information travel `L` buses away. A linear
   per-node readout predicts `|V|` (pu) and the angle. Training uses full-batch Adam on
   standardized features and labels. The whole network is plain NumPy
   (`power_system_studio/studies/graph_learning/gnn.py`) with hand-derived gradients that
   are finite-difference checked in the unit tests.
4. **Validate.** A separate validation split supplies the live curve and selects the
   best saved epoch. It does not update the weights.
5. **Test.** A third split stays untouched until training finishes. The report shows
   its mean/max absolute errors, the training/validation loss history, the surrogate
   versus Newton–Raphson on the starting snapshot, and the test scenario with the
   largest voltage-magnitude error.

## Node features

- Net scheduled P (pu) and Q (pu) at the bus
- Bus-type flags (Slack / PV / PQ)
- Scheduled starting voltage (slack and PV setpoints; flat start for PQ)

The slack bus is a boundary condition the operator fixes, so it is masked out of the
loss and the error metrics.

## Honest limits

- The reported test split measures same-distribution **interpolation** inside the
  sampled operating range on a **fixed
  topology**. Toggling a breaker, adding equipment, or leaving the sampled load range
  invalidates it — the panel clears stale results after any model edit or project switch.
- Repeatedly changing hyperparameters in response to the displayed test score makes
  that score part of model selection. Use a new seed or external evaluation set for a
  formal comparison.
- Only converged sampled scenarios enter the dataset. The report counts rejected
  invalid and divergent attempts, so this conditional sampling is visible.
- It is a teaching device for topology-aware machine learning, not a replacement for
  the physics solvers. Engineering decisions must come from the load-flow studies.

## Suggested classroom exercises

- Train with 1 layer, then 3 layers, and compare held-out angle error: why does a
  radial path need more hops than a meshed one?
- Reduce scenarios from 200 to 30 and watch the held-out loss curve separate from the
  training curve — a clean picture of overfitting.
- Compare the "Largest test |V| error" rows with the training snapshot: extreme sampled
  loadings are exactly where the surrogate is weakest.
