# Successor technical acceptance policy — 2026-12-11

Owner decision: a separate independent human reviewer is no longer mandatory for the post-cutoff parser engineering audit. This prospective policy supersedes earlier successor-document requirements for a separate reviewer, not the historical record.

- An authorized project operator (including the owner) may perform and sign the technical comparison and document their identity, code commits, input provenance, execution date, and results.
- Retain two genuinely distinct extraction implementations on the same authorized training snapshots. The same operator may execute both. Do not copy reference manifests to fabricate candidate manifests.
- Keep the existing five-manifest comparison, trusted snapshot and manifest digests, restricted custody, input/output isolation, completeness checks, discrepancy accounting and reproducibility. Authentication of inputs must not depend solely on self-declared scope or a digest supplied by the untrusted file.
- No separate non-author GitHub review is required by this successor audit policy. Any existing repository branch protection, custodian environment approval, secret handling and access permissions are unaffected. The operator must possess actual authorization to use the filtered input; no access to HOLDOUT.md or protected material is granted here.
- If the required real-data evidence and deployment checks succeed, label the result TECHNICALLY_REPRODUCED_SELF_ATTESTED (not independent validation). Otherwise retain PENDING or NOT VERIFIABLE as appropriate. Record independent_review=false unless a genuine review occurs.
- W47-EXACT-FIRSTWORD-NULL-01, its cutoff, historical non-author approval requirement, frozen protocol, gate, runner and workflow remain unchanged; W47 remains NOT VERIFIABLE. This document neither authorizes a scientific experiment nor changes its thresholds.

This change removes a human staffing dependency, not the data provenance or integrity gates. It does not claim that real training data have been recovered or evaluated.
