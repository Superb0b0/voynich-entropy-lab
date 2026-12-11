# Successor isolation contract (2026-12-11)

Engineering proposal only. W47 remains NOT VERIFIABLE and must not be dispatched. No new scientific protocol, data authorization or review is implied.

## Boundary design

1. Authorized preparer: the only stage permitted to see original transcriptions and the exclusion policy. Independently validate the existing policy without exporting its IDs. Generate exactly two training snapshots and an aggregate input manifest. Authenticate source, policy, preparer, and output digests through an independent reviewed channel.
2. Trusted controller: outside the analysis sandbox, check exact reviewed commit, code package digests, independently authenticated pins and run/attempt identity. Supply a receipt bound to the manifest digest through a separate authenticated channel. Do not treat a digest delivered by the artifact itself as trusted. Bind policy/preparer/code/parser/protocol hashes and run attempt in the controller's signed attestation (not yet implemented).
3. Analysis sandbox: only reviewed code, approved training bytes and trusted receipt/pins; no checkout, .git, repository credentials, original corpora, protected inventory, socket mounts, secrets, artifact service token or network. A future Linux container must have enforced network denial (e.g. Docker --network none), read-only root filesystem and read-only input mount, no host/credential mounts, non-root UID, dropped capabilities, no-new-privileges, bounded resources, and a dedicated output mount. Start a fresh sandbox after fetching inputs; the networked controller never executes the science. A workflow token being absent from env alone is not proof of isolation.
4. Integrity check: use snapshot_guard.validate_snapshot before computation; its returned verified bytes are the sole data input. Do not reopen untrusted paths after verification. Bind original and training digests to external pins. The private staging tree must not be writable by any other process. Reject extra files, links, mismatched sizes/digests, duplicate JSON keys, wrong head/run or missing receipt. Avoid emitting identifiers or source bytes. This helper does not establish the external trust root or constrain the OS.
5. Export only the reviewed aggregate schema. Test forbidden fields and output paths with synthetic data before any data access. Controller checks sandbox exit status, attestation, package digest, and result schema. No automatic fallback.

## Acceptance matrix

| Requirement | Status | Evidence / next action |
|---|---|---|
| Synthetic geometry reconciliation | PASS_LOCAL | reconcile_geometry.py, Git blob 793be3ed209fbf96cd148394c4ad4babf28c5579, SHA-256 5d96a43b2fb13168e5f706adf6af7a4018ae20e49671fb192290cba49093f9cd; six checks executed on 2026-12-11 |
| Local snapshot integrity | PASS_LOCAL | snapshot_guard.py, Git blob be4e84acedbd4b38b003b8deb8dc39e8b3344a96, SHA-256 752ce9d197833e3f1a936691e0595059f2b77e0addc0477822019f9b5b9280a6; 14 unittest cases passed; bytes verified against published Git blob |
| Independent source/policy and receipt authorization | PENDING | authorized verifier and authenticated controller; no self-attestation |
| End-to-end sandbox and egress denial | PENDING | demonstrate with synthetic fixture, no real corpora |
| Complete geometry manifests and exclusion register | PENDING | authorized training-only manifests; no protected IDs |
| Independent review of successor code and package | PENDING | exact reviewed head; not a W47 approval |
| W47 scientific authorization | EXPIRED | NOT VERIFIABLE; never reopen |

No CI was triggered by this work. Local test commands: python research/w47-postcutoff/reconcile_geometry.py and python research/w47-postcutoff/snapshot_guard.py. Local tests do not attest a production deployment. Do not open a PR on the audit branch without a separately authorized CI plan: global verify.yml runs on pull_request against a full checkout. No changes to W47 workflow, gate, protocol, baseline or holdout.
