# Computational data contract for the next checkpoint

`computational_contract.py` is the proposed executable compatibility reference for Claude. A numerical value, its source, and its professional approval are independent. Adopt terminology consistently at the source adapter, calculation input, result record and UI.

| Field | Contract |
|---|---|
| Origin | `synthetic`, `source_derived`, `user_assumed`, or `measured_or_ifc_derived`. Preserve the reference, original file SHA-256 and exact record locator, where applicable, plus edition, geography, date, licence, and extraction method. For IFC include the ordered revision and extraction convention. |
| Qualification | `draft`, `submitted`, `reviewed`, `qualified`, or `withdrawn`. Persist each transition with effective time, actor, evidence reference and previous state. Keep withdrawal effective for downstream resolution. |
| Value and compatibility | Finite typed decimal or null, explicit unit, basis, project and element scope. Keep the assessment boundary, declared unit, allocation, standard/indicator, price conditions and measurement convention in the basis reference. Avoid conflating (0) with missing. For carbon that legitimately permits negative flows, use a separately declared indicator/boundary policy. |
| Qualification receipt | Bind the immutable canonical input digest, verified project/IFC revision and policy version, scope and unit, recognised approver and authority, expiry, authorization purpose and revocation. Independently validate the receipt at consumption. Until a registry and authority exist, the qualified path is unavailable. |
| Research eligibility | An explicitly sourced or assumed value can support a labelled hypothetical result in the permitted scope. The result remains hypothetical even when some component inputs are qualified. Missing, unresolved, withdrawn or ineligible inputs must carry an unavailable reason. |
| External disclosure | Treat redistribution permission as distinct from use and qualification. Restrict exact code, rate, description and decomposition disclosure according to policy. Use a reviewed read-only source adapter that exposes a typed, limited, authorized response. |

Map `source_unqualified` to `source_derived` plus `submitted`. Separate legacy `hypothetical` into `draft` and an evidenced origin. Retain the auditable original row and derive new IDs or migration receipts outside frozen runs. The marker `synthetic:preliminary-scenario:…` cannot establish provenance. Recover the actual catalogue code and pinned source, user declaration or IFC evidence from the original assessment record. Quarantine ambiguous records. A legacy `qualified` flag without a transferable receipt remains reviewed in the compatibility layer.

Production calculation must reject incomplete objective comparability, cross-boundary factors, unknown feasibility and missing required inputs. A research result may expose a partial subtotal with scoped quantity coverage. Keep line-wise omissions attached to the total and disallow that subtotal as a complete objective by default. Weighting operates on already computed, basis-compatible objective values and cannot change input qualification.

From this directory, `& ..\..\.venv\Scripts\python.exe -B -m unittest -v test_computational_contract` passes five compatibility cases. The Python contract is isolated and does not change any applicant state or production path.
