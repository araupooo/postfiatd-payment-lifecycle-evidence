# Postfiatd Payment lifecycle evidence pack

Payment preflight and preclaim validation, partial payment
and DeliverMin bounds, SendMax and limit-quality semantics,
direct XRP reserve and destination creation, IOU ripple
paths, MPT payment paths, deposit authorization, freeze and
clawback interaction, delivered-amount semantics, ledger
entry interaction, feature gates, generic transactor order,
account-delete interaction, exact result codes and branch
order, and negative cases, at a pinned commit.
Evidence: `evidence/2026-12-24-payment/`
(REPORT.md, INDEX.md, harness/model.py,
scripts/verify-upstream-pin.sh, unedited logs, MANIFEST.sha256,
transcript archived in repo; the genuine clean-clone check
runs in CI at the final commit). CI: harness, upstream pin,
manifest, tamper detection, clean clone; separate
tamper-abort expected-failure workflow.
`ci-evidence.md` at the repository root archives the
verification evidence for this pack: harness result and
digest, manifest and tamper checks, and hosted CI run
evidence for the final commit.
