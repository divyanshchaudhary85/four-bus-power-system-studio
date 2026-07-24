# Equations, units, and sign conventions

## Per-unit bases

The system base is three-phase MVA. A bus nominal voltage is line-to-line kV.

\[
Z_{base,\Omega}=\frac{kV_{LL,base}^2}{MVA_{3\phi,base}},\qquad
I_{base,A}=\frac{MVA_{3\phi,base}\,1000}{\sqrt{3}\,kV_{LL,base}}
\]

\[
Z_{pu}=\frac{Z_\Omega}{Z_{base,\Omega}},\qquad
Z_{pu,new}=Z_{pu,old}\frac{S_{new}}{S_{old}}
\left(\frac{V_{old}}{V_{new}}\right)^2
\]

All specified powers are divided by the project MVA base. Generator P and capacitor Q are positive injections. Load P/Q and reactor Q are withdrawals. The UI asks for positive capacitor/reactor nameplate magnitude and applies the sign from shunt type.

## Line and transformer admittance

For a line, \(y=1/(r+jx)\). Total charging \(jb\) is split equally:

\[
Y_{ff}=Y_{tt}=y+j\frac b2,\quad Y_{ft}=Y_{tf}=-y
\]

For a transformer with complex from-side tap \(t=\tau e^{j\phi}\):

\[
Y_{ff}=\frac{y}{|t|^2},\quad
Y_{ft}=-\frac{y}{t^*},\quad
Y_{tf}=-\frac{y}{t},\quad
Y_{tt}=y
\]

Transformer nameplate impedance is converted from its own rating to system MVA base. Its magnitude is split into R and X using the entered X/R ratio.

An open in-service switch removes the controlled line/transformer from the active branch set before stamping. This avoids a fictitious impedance for an ideal switching device.

## AC nodal balance

With \(Y=G+jB\), voltage \(V_i\angle\theta_i\), and \(\theta_{ik}=\theta_i-\theta_k\):

\[
P_i=\sum_k V_iV_k(G_{ik}\cos\theta_{ik}+B_{ik}\sin\theta_{ik})
\]

\[
Q_i=\sum_k V_iV_k(G_{ik}\sin\theta_{ik}-B_{ik}\cos\theta_{ik})
\]

The Newton state contains all non-slack angles followed by PQ voltage magnitudes. The mismatch contains P for PV/PQ buses followed by Q for PQ buses:

\[
\begin{bmatrix}\Delta P\\\Delta Q\end{bmatrix}=
\begin{bmatrix}P^{spec}-P(V,\theta)\\Q^{spec}-Q(V,\theta)\end{bmatrix}
\]

Each iteration solves, without forming an inverse:

\[
\begin{bmatrix}H&N\\M&L\end{bmatrix}
\begin{bmatrix}\Delta\theta\\\Delta V\end{bmatrix}=
\begin{bmatrix}\Delta P\\\Delta Q\end{bmatrix}
\]

`studies/load_flow/equations.py` contains all diagonal and off-diagonal analytical partial derivatives. Tests compare them against finite differences.

## Gauss–Seidel AC update

Gauss–Seidel solves the same nonlinear AC equations but updates one non-slack bus at a time, immediately reusing the newest neighboring voltages:

\[
V_i^{k+1}=\frac{1}{Y_{ii}}
\left[\frac{(P_i^{spec}+jQ_i^{spec})^*}{(V_i^k)^*}
-\sum_{j\ne i}Y_{ij}V_j\right]
\]

For a PV bus, calculated Q is used in the update and the magnitude is reset to the generator voltage setpoint. The same one-way PV-to-PQ limit rule is applied. A sweep is complete after all non-slack buses have been visited; the full P/Q mismatch is then recalculated for convergence.

## DC power-flow approximation

DC power flow fixes all voltage magnitudes at 1 pu, ignores resistance, charging, reactive power, and loss, and assumes small angle differences. Each branch contributes approximately:

\[
P_{ij}\approx\frac{\theta_i-\theta_j-\phi_{ij}}{x_{ij}\tau_{ij}}
\]

After removing the slack angle row/column, the solver performs one dense linear solve:

\[
B_{red}\theta_{red}=P_{red}
\]

Its 1.0 pu magnitudes, zero MVAr, and zero losses are explicit assumptions and must not be interpreted as AC calculation results.

## PV reactive limits

At a PV bus the calculated net Q injection is converted to generator output by adding bus load and subtracting shunt injection. When it violates the aggregate generator limits, Q generation is clamped, the net specified Q is rebuilt, and the bus changes from PV to PQ for the remainder of the solution.

## Branch powers and losses

Using the branch terminal stamp:

\[
I_{from}=Y_{ff}V_f+Y_{ft}V_t,\quad
S_{from}=V_f I_{from}^*
\]

The to terminal is analogous. Complex branch loss is \(S_{from}+S_{to}\). Loading is the larger terminal MVA divided by the nameplate rating.

## Current AC-model assumptions

- Balanced positive-sequence steady state at nominal frequency.
- One slack bus and one connected electrical island.
- Constant-power loads; ZIP fields are stored but not yet active.
- No automatic tap control, switched-shunt control, generator dispatch optimization, or frequency response.
- Short-circuit source impedances are stored but not used by load flow.
