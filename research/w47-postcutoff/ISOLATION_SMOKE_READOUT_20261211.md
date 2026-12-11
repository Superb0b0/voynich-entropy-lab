# Synthetic isolation smoke readout — 2026-12-11

Status: PASS_LOCAL_SYNTHETIC_ISOLATION; PRODUCTION_ISOLATION_PENDING.
W47 scientific status remains NOT VERIFIABLE. No dispatch or data evaluation.

## Executed evidence

Two successive local executions of synthetic_isolation_probe.py exited successfully and produced the same 18/18 positive checks. The published Git blob was compared to the locally tested file and matches exactly.

- Source commit: 3b8ca0f828034d2a99ac84a6a6476b5d3457a4a0
- Source Git blob: 41f86461eb36ff99e5dff745ea3372424672b719
- Source SHA-256: 8d43b922836ff653c76ed248fe6f4949f401cdbef74c93a21b68430b9291a190
- Second run stdout SHA-256: 9b8cf1f2b6156ccc0acc0b9090a1e9aa02c7c60de2bd7dda2aa8b32b230e7176
- Environment: Linux x86_64, Python 3.13.5, libseccomp 2.6.0-2.
- Reproduce in a disposable, trusted Linux test environment with root and libseccomp.so.2: python synthetic_isolation_probe.py. Never supply manuscript data.

The environment did not permit unshare network namespaces (Operation not permitted); Landlock ABI probe returned ENOSYS. Instead, the disposable subprocess was chrooted into a newly created synthetic staging tree, supplementary groups cleared, UID/GID dropped to 65534, no_new_privs set, non-stdio FDs closed, environment cleared, and a default-deny seccomp allowlist installed. The fixture input and root are read-only by discretionary permissions; only a dedicated output directory is writable. CPU, file size, core and FD limits are set.

## Observed checks (all true)

```json
{
  "checks": {
    "chroot_escape_denied": true,
    "environment_empty": true,
    "exec_denied": true,
    "fork_denied": true,
    "host_file_denied": true,
    "input_read_only": true,
    "ipv4_socket_denied": true,
    "ipv6_socket_denied": true,
    "output_allowlist": true,
    "outside_fixture_unchanged": true,
    "parent_traversal_denied": true,
    "privilege_regain_denied": true,
    "proc_absent": true,
    "root_not_writable": true,
    "socketpair_denied": true,
    "synthetic_input_integrity": true,
    "uid_gid_dropped": true,
    "unix_socket_denied": true
  },
  "scope": "SYNTHETIC_ONLY"
}
```
PASS: 18 synthetic isolation checks

## Limitations and next acceptance gates

This is a local mechanism smoke test with a trusted Python probe, not a fully integrated runner test, network namespace, hostile-kernel defense, external independent review, or evidence that GitHub Actions has this configuration. No real credentials were injected; only a dummy environment variable was used. Socket creation was refused (no real outbound connection attempted). Output allowlist was inspected by the parent on the fixture run, not a general output confinement guarantee. Production must separately prove code/package identity, descriptor/environment isolation, read-only mounts or equivalent, no credential availability, no egress, result schema, and trusted receipt binding with an end-to-end synthetic run. No parser, corpus or holdout data were loaded. No existing workflow, gate, protocol, baseline or W47 runner changed. Do not mark the original gate VERIFIED.

Next: integrate the existing snapshot_guard with a synthetic-only analysis worker under an authenticated controller, test the full fail-closed flow, then seek independent review and authorized training-only manifests. Do not open a PR or start global verify.yml on a full checkout as part of this audit.
