# Integrated synthetic pipeline — 2026-12-11

Status: PASS_LOCAL_SYNTHETIC_END_TO_END. Not parser certification, production isolation, or scientific authorization. W47 remains NOT VERIFIABLE.

## Reproducible evidence
Source commit 2444cb9364ff531ad52c3d4ca995e359d24172c6; Git blob 4531f9a724c70a06fcfaec3e6510dcb52e45c980; SHA-256 2b2f01432b56326b3bd1478eade2eba2c1435df0a1f0c1b60ead65d744145355. Published bytes matched local tested Git blob. Locally reconstructed dependencies were verified against their published Git blobs: snapshot_guard.py be4e84acedbd4b38b003b8deb8dc39e8b3344a96, reconcile_geometry.py 793be3ed209fbf96cd148394c4ad4babf28c5579, synthetic_isolation_probe.py 41f86461eb36ff99e5dff745ea3372424672b719. All three original self-tests were rerun successfully (14 unittest cases; 6 geometry checks as reported by helper; 18 isolation checks). Python 3.13.5, Linux, libseccomp.so.2.

Command in a disposable trusted Linux root test environment: python synthetic_pipeline.py. Accepts no external data.

Observed stdout:
```json
{"cases": {"changed_data": "PASS", "extra_file": "PASS", "rewritten_manifest": "PASS", "valid": "PASS", "wrong_head": "PASS", "wrong_receipt": "PASS", "wrong_run": "PASS"}, "deterministic_replay": true, "result_sha256": "9483328e1d7cd2e3c8b616456103707f2915b5015011ec44cf4c63d5f07fc7d7", "scope": "SYNTHETIC_ONLY"}
```

All seven scenarios matched expected exit codes. The valid case generated exact expected aggregate JSON (2 structural blocks, 1 historical block, 1 exact match, 1 structural-only, 0 historical-only); repeated valid case yielded identical bytes. Six invalid cases returned 23 with an empty output directory. Network socket creation, external fictional file access and write to synthetic training input were denied in each worker. Input and outside fixture bytes were unchanged. The worker uses only verified bytes for reconciliation. The harness independently compares output against an exact expected schema. No original transcriptions, holdout, identifiers or scientific computation involved.

## Remaining acceptance conditions
- This is not a real IVTFF parser comparison: the artificial fixtures represent geometry on either side, not real transcription streams.
- Trusted pins and receipt are fixed synthetic fixtures; real authenticated independent provenance and signed controller binding are not implemented.
- Default-deny seccomp/chroot is locally exercised; real deployment, package provenance, credential/egress policy and production sandbox remain unverified. Trusted code imports occur before entering sandbox; no unreviewed code may be loaded.
- Per-block and per-locus training-only manifests, including exclusion reasons, remain absent and require an authorized verifier and independent review.
- Do not edit frozen gate, protocol, runner, baseline, holdout or workflow; do not dispatch or open a PR that would automatically run global verify.yml on full checkout.

Next checkpoint: obtain restricted, authorized training-only geometry manifests and a separately authenticated trust root; perform independent structural comparison without computing any scientific endpoint. Do not equate this local technical result with W47 approval.
