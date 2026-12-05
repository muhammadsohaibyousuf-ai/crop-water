# Model and numerical methods

## State and units

`S` is plant-available root-zone storage **above permanent wilting point**, in mm.
It is not total volumetric soil moisture. Total available water is `TAW`;
depletion is `Dr = TAW - S`. The physiological threshold is `RAW = p TAW`.
TAW may be estimated as `1000 (theta_FC - theta_WP) Zr`, with volumetric fractions
and root depth in metres. Root depth and TAW remain constant within a run.

## One daily step

1. Read rainfall `P`, reference ET `ET0`, and crop coefficient `Kc`.
2. Remove assumed runoff `RO = runoff_fraction P`.
3. Let the selected policy request **net infiltrated** irrigation. Apply the
   lesser of the request, daily cap, and remaining seasonal budget.
4. Add effective rainfall and applied irrigation to storage: `W = S + P - RO + I`.
   Compute wet-start depletion `Dwet = max(0, TAW - W)`.
5. Set `Ks = 1` if `Dwet <= RAW`, otherwise
   `Ks = (TAW - Dwet) / (TAW - RAW)`, bounded below by zero.
6. Compute potential ET `ETp = Kc ET0` and actual ET
   `ETa = min(Ks ETp, W)`.
7. Drain excess **after ET**: `DP = max(0, W - ETa - TAW)`.
8. Update `S_next = W - ETa - DP`, bounded to `[0, TAW]` for floating-point noise.

The discrete conservation identity is

```math
S_{i+1} - S_i = P_i - RO_i + I_i - ET_{a,i} - DP_i.
```

Every output row contains a residual for this identity. The seasonal residual
uses initial/final storage and sums all fluxes independently. TAW=0 and
non-finite/negative inputs are rejected. At p=1, all admissible depletion is
unstressed; actual ET is still capped by water supply, avoiding division by zero.

This follows the structure of FAO-56 single-coefficient ET and root-zone balance
(equations 81–88) with explicitly early rainfall/irrigation. Within-day variation
is unresolved; a day that starts wet can cross RAW before its end. The ET supply
cap prevents negative storage but is not a subdaily stress integration scheme.

## Irrigation policies

| Policy | Decision |
| --- | --- |
| Rainfed | Apply no irrigation |
| Prescribed | Request the input day's `irrigation_mm` |
| Fixed interval | Request fixed depth on indices 0, interval, 2×interval, … |
| Threshold | If wet-start depletion plus potential ET exceeds trigger×TAW, request refill to target×TAW depletion |

The physiological `p` is separate from management trigger/target. Requested and
applied irrigation are separate outputs; unfulfilled requests are reported.
All policies share the same cap/budget machinery. Prescribed irrigation is not
added again when another policy is selected. Net irrigation excludes conveyance
and application losses; these outputs are not pumped gross-water requirements.

Automatic policies use today's rain and ET0, not future days. In this historical
experiment they are known inputs; field use would require forecasts or a revised
decision rule. No operational forecasting accuracy is claimed.

## Weather preprocessing

The case study uses FAO-56 Hargreaves equation 52:

```math
ET_0 = \max\{0,\; 0.0023(T_{mean}+17.8)\sqrt{T_{max}-T_{min}}\;(0.408 R_a)\}.
```

Here `Ra` from equations 21 and 23–25 is in MJ/m²/day. The **0.408 conversion**
is necessary because equation 52 expects equivalent evaporation in mm/day.
`Tmean` is `(Tmax+Tmin)/2`, not a separately measured daily average. Day-of-year
includes leap days; the FAO astronomical equations retain their 365 denominator.
Polar arccos inputs are clipped to [-1,1]; polar winter radiation is zero.

This temperature-only method is uncalibrated for Lahore and can be biased by
wind and humidity. No claim is made that it equals FAO Penman–Monteith ET0.

## Constrained finite search

The search enumerates management triggers `{.25,.35,.45,.55,.65,.75,.85}`, targets
`{0,.15,.30,.45}`, and seasonal caps `{100,150,200,250,300,400,500}` mm. Pairs with
target ≥ trigger are excluded: **168 candidates** remain. TAW=120 mm, p=.55,
initial storage=120 mm, daily cap=40 mm, and runoff=0 are held fixed.

Feasibility requires seasonal `sum(ETp - ETa)/sum(ETp) <= .05` and final storage
≥48 mm. Zero potential seasonal ET is defined to have zero ET deficit fraction.
Minimize `I_total + S_initial - S_final`. Ties use applied irrigation, ET deficit,
trigger, target, then budget in ascending order. Floating-point feasibility
tolerances are 1e-12 for deficit fraction and 1e-9 mm for storage. Infeasibility
returns `None` and is reported rather than presenting an invalid optimum.

This is exact enumeration over the specified policy grid. It is not a global
optimum over arbitrary daily schedules. Selection and assessment use one
historical season; holdout performance is not established.

Sensitivity holds the chosen trigger/target/budget fixed and evaluates every
combination of TAW, ET0, and rainfall multipliers `{.8,1,1.2}` (27 scenarios).
Initial water stays at field capacity relative to each scenario's TAW. Capacity
uncertainty therefore changes both storage and initial water. These ranges are
assumed perturbations, not probabilistic uncertainty or confidence intervals.

## References

Allen, R.G., Pereira, L.S., Raes, D., and Smith, M. (1998). *Crop
evapotranspiration: Guidelines for computing crop water requirements*. FAO
Irrigation and Drainage Paper 56.

- [Chapter 3: weather methods, radiation and Hargreaves](https://www.fao.org/4/X0490E/x0490e07.htm)
- [Chapter 6: single crop coefficients and indicative stages](https://www.fao.org/4/X0490E/x0490e0b.htm)
- [Chapter 8: water stress, soil-water balance, and examples](https://www.fao.org/4/X0490E/x0490e0e.htm)
