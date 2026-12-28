---
name: skill-creator
description: Use when adding or revising repository role guidance and its safe checks.
---

# Skill creator

## Inputs

Identify an observed routing failure, role owner, conflicting instructions and [authoring limits](../../docs/superpowers/README.md). This role only covers repository documentation.

## Checks

From the trusted repository root, stop on the first failure.

```sh
python3 -B -m validation.knowledge
python3 -B -m unittest discover -s tests -p check_knowledge.py -v
```

Capture the failing scenario first. Write a narrow Use when trigger and one trusted offline example. Register role and links with the checker. Verify commands independently from reviewed source. Give a fresh specialist the same scenario without the expected decision.

## Output

Record provenance, baseline behavior, changed decision, validator results and remaining limitations. Keep existing digests intact.

## Stop

Reject installation hooks, automatic network operations or new permissions. Escalate ambiguous authority and unverified external guidance to the maintainer.
