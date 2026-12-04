# Phase B open findings

| Case | Finding | Evidence needed for closure |
|---|---|---|
| LC-REG-03 | Direct completion returns 422 when the completion rationale is missing. Bulk lifecycle POST returns 200 and records Completed for the same omission. The demo scenario also writes completed statuses independently of the direct-stage rule. | Apply completion evidence policy to every project status-write path, then rerun the direct, bulk, scenario, and regression controls on a newly frozen candidate. |
| Repository integrity | Combined gate remains red with 3 changed and 180 additional protected paths. Registered provenance passed 9/9. | Separate integrity reconciliation transaction and explicit approval. |

See the [acceptance results](ACCEPTANCE_RESULTS.csv).
