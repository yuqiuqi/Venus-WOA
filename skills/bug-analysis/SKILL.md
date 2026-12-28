---
name: bug-analysis
description: Use when tracing a surviving mutant, unexpected acceptance or interrupted offline rehearsal.
---

# Bug analysis

## Inputs

Keep the failing SHA, exact command, sanitized input, actual outcome and independent expectation. Use [reverse review](../../docs/reverse-review.md).

## Checks

From the trusted repository root, stop on the first failure.

```sh
(cd toolbox && GOTOOLCHAIN=local GOPROXY=off GOWORK=off CGO_ENABLED=0 go test -count=1 -tags=purego -trimpath -buildvcs=false -run '^TestInputTimeout$/^P$' -v)
```

With Go 1.27.5 confirm subtest P actually ran. The final synthetic response lacks its newline when the reader times out. Verify that the pause survives. Trace the smallest reproducer to the input guard, rerun it after repair and check neighboring boundaries before regression.

## Output

Record the contract, failing line, minimal change, original failure replay and residual uncertainty.

## Stop

Escalate ambiguous outcomes to QA. Never retry an uncertain write or weaken the guard.
