# W47 closure / parser reconciliation — 2026-12-11

## Decision (post-cutoff, engineering only)

W47-EXACT-FIRSTWORD-NULL-01: **NOT VERIFIABLE**. Parser certification remains PENDING; no experiment authorized. Deadline 2026-11-20T17:00:00Z has elapsed. The GitHub review API returned no review submissions for PR #26 on 2026-12-11. The inspected gate.json at head 5115a357cef2b1a3a38db92fa1e7d39531f304e3 contains empty evidence commit/hash fields. This is a retrospective audit, not a pre-cutoff attestation. Do not edit the gate, dispatch W47, or change the deadline.

Frozen protocol commit 69b32db1126c99cb4230b05c7bb33e5292aa6d45; declared SHA-256 22b4a8bc3951f6ccf06aeffffc9e45a016e33847ee51d3fe67f1d35751494f90. No changes to protocol, RC1.2, RC1.4.2, G0, partition, main, or HOLDOUT.md. No corpus or partition identifiers were accessed for this audit.

## #33: distinguish the populations

Historical source: [EXP_SEQ_05_analysis_original.py](https://github.com/Superb0b0/voynich-entropy-lab/blob/audit/g0-reconciliation-candidates-20261115/research/g0_sources/EXP_SEQ_05_analysis_original.py), blob 25438037b6ae887d6a379bc7dbb06974aba2f133. Its read()/close() retains cleaned nonempty P rows, closes on new page, start, end or EOF, and retains only blocks of >=4 rows and homogeneous A/B language.

[Historical aggregate](https://github.com/Superb0b0/voynich-entropy-lab/blob/audit/g0-reconciliation-candidates-20261115/research/g0_sources/exp_seq_05_replay_aggregate.json), blob 0df857f7965b09b2232e532cbd320e0e0324e169, reports 491 blocks under that length/language rule, 4130 loci and 35492 tokens. The narrower historical selection (4<=L<=9 and 6–10 tokens in each of first four rows) retained 75 A and 30 B blocks = 105. The separate IVTFF structural audit reports 740 blocks. Therefore 740 is a structural census, not the historical filtered count. The net gap 249 is NOT a proven count of set differences; an exact per-block reconciliation remains pending. Never transfer historical filters into W47.

## Evidence inventory (historical, not newly executed)

Sources: [EVIDENCE_RECOVERY](../week47-qo-decision/EVIDENCE_RECOVERY_20261116.md), [TECHNICAL_READOUT](../week47-qo-decision/TECHNICAL_READOUT_20261116.md), [STRUCTURAL_AUDIT_FINDINGS](../week47-qo-decision/STRUCTURAL_AUDIT_FINDINGS_20261116.md). These document archived aggregate evidence; their data were not re-derived here.

| Structural quantity | ZL3b | IT2a |
|---|---:|---:|
| Blocks | 740 | 772 |
| P loci | 4130 | 4118 |
| Tokens | 35492 | 34510 |
| Types | 6980 | 7088 |
| P outside blocks | 13 | 0 |
| Strict pairs | 3281 | 3307 |

672 blocks and 2897 block-scoped pairs shared; 68/100 unshared blocks and 384/410 unshared pairs. Counts reconcile arithmetically. Historical independent implementation comparison reports zero within-transcription token/structure discrepancies; this is not third-party review or equivalence between transcriptions. Training geometry: 601/628 blocks, 548 common, 521 exact A/B blocks, 2241 common pairs, 75 folios with matched blocks (not necessarily contributing pairs). Full-corpus and training totals must never be conflated.

GitHub Actions queried for exact head 5115a357cef2b1a3a38db92fa1e7d39531f304e3:
- policy provenance [44084762196](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762196): success
- synthetic oracle [44084762145](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762145): success
- structural audit [44084762130](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762130): success
- gated [44084762122](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762122): guard-tests success, all four downstream jobs skipped
- isolation smoke [44084762247](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762247): success
- training alignment [44084762377](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762377): success
- independent parser [44084762166](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762166): success
- legacy verifier [44084762663](https://github.com/Superb0b0/voynich-entropy-lab/actions/runs/44084762663): failure; do not waive.

Artifact API returned no artifacts for the last two training/parity runs queried. The recorded aggregate reports are not replacements for the missing immutable detailed manifests.

## #31: specific follow-up engineering findings

Runner and preparer exist. Checkout-free job is an improvement, not a complete trust boundary. Static inspection finds run_locked.prepare() checks actual training SHA against the supplied manifest but does not call require_frozen_training_digest() or verify original_sha256; the manifest is not by itself a trusted authorization. A future runner must bind exact snapshot digests, preparer and policy to a trusted receipt, independently enforce the fixed digests and validate an allowlisted artifact layout. Experiment currently receives GITHUB_TOKEN with contents:read; absence of .git does not eliminate API/network access to full repository. For a successor design, require only least-privilege run metadata access, no corpus-readable credentials, enforce/attest egress and code packaging, and test tampered snapshots on synthetic fixtures. Do not change W47 to apply these remedies retrospectively.

## Minimal successor certification package (all pending unless explicitly evidenced)

1. Block manifest: separately retain raw IVTFF structural blocks and historical filtered geometry. Include incomplete/divergent blocks, outside loci, closure reason, page and physical order; compare exact ordered loci, not totals.
2. Locus/adjacency manifest: RC1.2 token sequence and first word checked by authorized verifier, including every excluded physical edge and reason; cross-transcription mapping on allowed training only. Keep detailed materials restricted, publish aggregate digests only, no protected IDs or text.
3. Difference register: duplicates, missing rows, nested starts, orphan ends, page resets, empty P, interposed L/C/R, Currier exceptions, exact and nonexact cross-transcription geometry. No fabricated zeroes.
4. Parser parity summary with immutable manifest references, canonical hashes, test results and limitations. Do not present this closure memo as the W47 parser gate JSON.
5. Training provenance and isolation report: verify authorized policy and both original/training hashes independently; verify same-run receipt and least privilege.
6. Independent human review of exact successor commit and artifacts; distinct from second implementation or AI review.
7. This closure memo: W47 NOT VERIFIABLE; separate future study only under a new freeze and explicit authorization. No holdout release.

Next: use synthetic geometry reconciliation first, then an authorized verifier can compare training-only derived manifests. This branch is not a PR because opening any PR automatically starts the global verify.yml on a full checkout; that is outside this audit's no-holdout scope. No workflow dispatch, approval, merge or issue closure is implied.
