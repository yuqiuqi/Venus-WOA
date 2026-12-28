# Maintaining the specialist roles

The knowledge maintainer uses [the role index](../../skills/README.md) and [repository authoring role](../../skills/skill-creator/SKILL.md). These are repository instructions. Nothing is installed automatically.

The supplied Codex skill-creator and Superpowers writing-skills guidance informed the workflow. Their supplied instructions were read as guidance only. No third-party script, runtime dependency or license grant is bundled. No versioned upstream installation is assumed. The supplied system skill-creator SHA-256 was `6656e54755638e8efcf275a472b9672eaa8a9a1b9e59dc210e275b03b59e1e66`. Its local quick_validate.py at `ee6dba90f44d37171c5a6edb8095979c54919ff6822c1a907afca2e78c48738c` checked the role files with PyYAML 6.0.3. The hosted writing-skills text had no verified release number. No redistribution of these tools is assumed.

1. Show a concrete missing route or incorrect decision on the prior revision. Record the task and available evidence.
2. Scope the role to one decision. Document inputs, a manual offline check, output and escalation. Audit rights and permissions. Update the index and reviewed check inventory together.
3. Run `python3 -B -m validation.knowledge` and `python3 -B -m unittest discover -s tests -p check_knowledge.py -v`. Inspect all example commands independently before executing them from trusted source.
4. Give a fresh reviewer the A04/A05 question from [the index](../README.md). Require the actual replay path and distinct physical and runtime states. Preserve the answer and fix any ambiguity before independent PR review.

Structural checks cannot establish correctness of prose. Review meaning, especially execution claims, on every affected path.

## Initial verification record

At base `20a717388ff59bbc282068ee8959518fd9d4c528` the dedicated indexes and roles were absent. The first negative scope example replaced the explanatory label and escaped a row-only check. The suite now exercises both locations. Adding a module under tools also broke the frozen source inventory. Moving it to validation restored the original A04 summary without changing any pin.

During preparation the manual examples ran under Linux x64. A04, A05 and C07 summaries reported no helper execution. Python discovery ran 68 tests including the 11 selected methods. These counts have no relationship to 68 physical requirements. The toolbox timeout subtest P ran, and the offline reverse review killed seven mutations. The evidence command still reported the historical Windows toolbox failure and WDK compilation and link as NOT_ATTEMPTED. See [Windows replay](../research/windows-replay.md). Record fresh results separately.

Independent review found a second failure. Changing a historical table heading or inserting an unframed Markdown row could falsely suggest fresh execution. Negative tests reproduced both and a changed case header. The checker now requires one contiguous canonical table per case or replay page. Keep prose outside these tables free of pipe characters.
