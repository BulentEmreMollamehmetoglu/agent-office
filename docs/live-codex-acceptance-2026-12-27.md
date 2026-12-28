# Live Codex acceptance — 2026-12-27

This is a recorded local acceptance run, not a hosted production deployment or a performance benchmark.

## Environment and scope

- Tested source commit: `8ee91b82ca48bf409704bafbfbd69203a6456201`.
- Ubuntu WSL 2, Python 3.12.16, official complete Codex CLI package version 0.174.0. The package checksum was verified against the public release metadata. The complete package includes the code-mode host required by the selected model.
- Dedicated private Codex home and scratch directory, ChatGPT sign-in, and a temporary Linux mount namespace that hides Windows drives while preserving the existing Ubuntu DNS resolver.
- The existing text-only runner, read-only sandbox, disabled shell/connector features, event validation, review ticket, retry cap and approval gate were unchanged.
- Requested model: `gpt-6.3-astra`, reasoning effort low; no fixture or local fake provider was selected.

## Acceptance task

Review the factual claims and limitations of a five-scene educational video draft about [AtlasKV](https://github.com/BulentEmreMollamehmetoglu/AtlasKV), using only the public repository notes supplied as input. The CEO routed the request to one Analyst. A fresh dispatch review authorized exactly that specialist request.

The Analyst returned a structured English editorial assessment, which distinguished a general Raft explanation from repository-specific evidence. It identified corrections to the write-path wording, clarified the difference between committed and uncommitted writes during a leadership change, and retained the educational-project and local-testing caveats.

## Observed evidence

| Check | Result |
|---|---|
| Python regression suite | 67 tests passed |
| Live runner mode | Codex CLI, non-fixture |
| Specialist processes for successful task | 1 |
| Event sequence | `thread.started` → `turn.started` → `item.completed` (agent message) → `turn.completed` |
| Final JSON and task/role validation | Passed |
| Specialist and reviewer result | Persisted; task reached pending human review |
| Export before human approval | Rejected |
| Restart recovery | Same saved output and pending review state restored |

The observed output included the following closing narration draft:

> A committed write survives a Raft leadership change, but if the leader fails before replying, the client may not know whether the write committed. AtlasKV’s reported local tests illustrate recovery in an educational setting, without proving correctness or establishing production readiness.

Earlier unsuccessful processes were retained as failures rather than silently accepted or retried beyond the existing cap. Diagnosis identified a resolver problem in the temporary isolation namespace and the missing code-mode host in the standalone CLI binary. Restoring the existing resolver inside the namespace and using the verified complete package resolved those installation issues.

## Reproduction

Run the [operator setup](../README.md#operator-setup) with a trusted POSIX environment, a dedicated authenticated Codex home and the complete official CLI package. Use non-sensitive public notes and one reviewed specialist assignment. Verify the completed event sequence, persisted result after restart and pre-approval export rejection. The result still requires human review.

No publication, repository edit, autonomous external action, production customer traffic, multi-user hosting, or completed video rendering was tested. Do not treat this recorded local result as a general reliability, latency, token-cost, or production-readiness guarantee.
