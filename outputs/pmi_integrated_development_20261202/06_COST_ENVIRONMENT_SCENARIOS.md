# Cost, environmental and scenario architecture

The R0 path's direct reference cost is deterministic and uses BCCA Andalucía December 2023 inputs via `pmi_core.estimation`. It belongs to its controlled fixture. The existing model evidence inspected concerns duration or schedule prediction. The [historical research audit](../../docs/research/2026-11-30_ai_track_assessment.md) identifies Mendeley tabular MLP targeting `ProjDura` with an unresolved unit and weak validation, and historical DSLIB, Cambridge and synthetic graph work. The Cambridge development results address reported elapsed days, with near-zero R². This audit discovered no trained cost estimator with substantiated cost labels and validation. C02 addresses a separate synthetic GraphSAGE hypothesis. The current frontend should expose cost or environmental results only when qualified inputs and evidence exist.

## Input and aggregation contracts

The candidate's `scenarios.py` supplies generic Decimal calculators and ranking using disposable examples. A rate line binds a material, work package or resource occurrence to its physical quantity, matching rate unit, amount, currency, price date, geography, evidence quality and coverage set. Use explicit units such as m³, person-hour, crew-hour or equipment-hour. Resolve labour productivity and crew makeup upstream before emitting resource hours. Specify whether formwork occupancy is charged by set-time, area or composite rate and tie equipment occupancy to measured utilization. An occurrence coverage key prevents adding itemized labour, material or equipment that a composite price already covers. The function refuses cross-currency or geographic totals. No exchange rate, imputed productivity or fallback price exists.

An environmental line supplies material occurrence, amount, declared EPD unit, sourced kg CO₂e factor, explicit compatible life-cycle boundary, transport assumptions and dated quality/source metadata. The generic calculator refuses mixed boundaries, units or geographic applicability. Missing factors do not become zero. An eventual authoring layer should also identify EPD model, programme/operator, version, validity dates and impact category. Do not mix declared product modules with site-specific transport without an explicit aggregation design.

| Scenario | Future qualification and objective |
|---|---|
| A | Minimize qualified cost over feasible candidates with comparable price scope. |
| B | Minimize qualified environmental impact with comparable declared units and boundaries. |
| C | Minimize feasible elapsed duration from an authorized schedule with compatible calendars. |
| D | Rank jointly qualified alternatives using explicit stakeholder weights and documented scales. Compare the Pareto frontier and report sensitivity before adopting weights. |

Feasibility is a hard filter before scoring. Existing CPM builds the precedence/calendar comparator. CP-SAT generates resource-feasible proposals only for authorized inputs. Deterministic cost and environmental evaluations attach provenance to feasible candidates. Future learned predictions can inform priors or uncertainty after validation and never replace hard precedence, safety or qualification gates. The synthetic tests exercise composite overlap refusal, dimensional validation, boundary comparability and hard feasibility. No S4 cost, carbon, duration or optimization was calculated.
