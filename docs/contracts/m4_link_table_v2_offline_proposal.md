# T11 proposal for offline-derived identity evidence

Propose `pmi-m4-link-table/2` as a separate version. Retain the frozen v1 reader and its status transitions. In v2, bind an offline row to the S4 version label, the registered computational IFC SHA-256, the exact Ahmed crosswalk SHA-256, and the exact row carrying the IFC GlobalId, PMI element ID and Speckle application ID. Check uniqueness in that version and require every mapped GlobalId to appear in the corresponding IFC identity set. Recompute the digests before accepting crosswalk evidence.

| Independent record | Values and evidence |
|---|---|
| Offline identity | `offline_crosswalk_unchecked` or `offline_crosswalk_digest_verified`. The verified state means pinned IFC and crosswalk bytes with matching version and identifiers. |
| PMI renderer selection | `not_run`, `passed`, or `failed`. A result binds renderer build/digest, viewer payload digest, pinned source and crosswalk, the tested element and activity, both selection directions, and an evidence log. Mark synthetic fixtures explicitly. |
| Official Speckle viewer selection | Use live evidence under the existing v1 protocol. For S4 this remains `not_run`. |

A changed digest, a duplicate ID, an unknown GlobalId, or a cross-version source mismatch invalidates dependent v2 records. Selection evidence applies to the tested renderer and payload. Offline evidence grants no v1 status promotion, unresolved mappings remain null, and neither viewer status changes engineering approval or D13. Implementation awaits review of this proposal. [Existing v1 contract](m4_link_table_contract.md) · [S4 source registry](s4_source_registration.json)
