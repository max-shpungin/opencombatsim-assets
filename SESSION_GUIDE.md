# Which Astra session should I use?

Ask **“What should I run next?”** in the current chat. Astra previews the next slice without claiming it, checks for unfinished work, and gives you one line with the mode, effort and reason. You can then start a fresh session and say **“Start the next Track B slice.”** For existing work say **“Resume `<task-slug>`”** (e.g. **“Resume `f5f-cockpit-batch`”**). No technical prompt or standing approval is needed.

## Instructions for Astra

Use `python tools/proto/start_next_task.py --dry-run --no-fetch --advice` for the local recommendation. Identify outstanding work on the current branch first. For a specific slice append `--id <task-slug>`. At the end of each completed slice preview the next one and include its recommendation in the handoff. Mention where a dependency or pending decision affects selection. On resume check the last checkpoint and choose effort for the remaining problem. Do not restart a cleanly progressing slice solely to change a setting.

The queue's work profile supplies a default. Session duration and reasoning effort are separate choices. The labels below are preferences when available in Max's interface. The launcher recommends settings. It cannot change model settings, inspect remaining credits or guarantee token costs.

| Profile | Default | Reason |
|---|---|---|
| routine | Dedicated Astra · Medium | Narrow repeat of a proven method, known inputs, immediate test. |
| focused | Dedicated Astra · High | A bounded design or integration decision with a clear end point. |
| signature | Dedicated Astra · Extra High | A difficult visible form, uncertain perspective, novel interface or high-impact design decision. |
| batch | Persistent · High | Repeated variants or captures with an approved master, objective checks and a fixed list. |
| experiment | Dedicated Astra · Extra High | Decide the methodology or interpret a consequential result. Use Persistent for a separate long measurement run only after the protocol is frozen. |

## Aircraft skills

The coordinator runs this workflow as part of the existing assignment. Max can keep using the ordinary start and resume requests. Read the project `SKILL.md` for each applicable role when reaching that step. Do not launch an exterior wizard during a resume, a status check or a queued claim that already has a brief. Loading a skill does not authorize a new task, file scope or approval.

| Work step | Project skill and responsibility |
| --- | --- |
| Start or resume a cockpit | [prepare-cockpit](.agents/skills/prepare-cockpit/SKILL.md) recovers the exact variant, study views, controls, protected geometry, prior approval and station coverage. |
| Set up or supervise an exterior | Keep [gather-exterior-refs](.agents/skills/gather-exterior-refs/SKILL.md), [new-exterior](.agents/skills/new-exterior/SKILL.md) and [exterior-director](.agents/skills/exterior-director/SKILL.md) within their established triggers. |
| Build or correct aircraft art | Use [aircraft-modeling](.agents/skills/aircraft-modeling/SKILL.md) for construction and motion and [aircraft-texturing](.agents/skills/aircraft-texturing/SKILL.md) for UVs, surfaces and markings. Feed relevant historical retests to authors. |
| Freeze and inspect | [inspect-unreal](.agents/skills/inspect-unreal/SKILL.md) covers UE import, player views, state changes and actual delivery files. Use the task's required validators and evidence format. |
| Review and retest | Use [review-cockpit](.agents/skills/review-cockpit/SKILL.md) for stations or [review-exterior](.agents/skills/review-exterior/SKILL.md) for exterior assemblies. Keep separate hero integration review. Apply both scopes to family fit without starting new production tasks. |

For an older linked worktree, locate the main checkout with `git worktree list`. Read skill files there even if the current chat's skill list predates them. Run shared read-only tools from that checkout with absolute paths to the active task. Use the active task worktree for its queue, evidence, generation, write limits and official checks. No checkout switch, copied skill or production merge is necessary. For audits and experiments only apply the relevant evidence and review steps. Keep the task-specific protocol.

## Review maintenance

The coordinator checks [the shared workflow](tools/asset_quality/WORKFLOW.md) on start or resume, after findings and before handoff. Run `python -B tools/proto/aircraft_workflow.py` from the skills checkout to discover logs across this repository's worktrees. Use the listed relevant paths with the shared `brief`, `append` and `maintenance` commands. Resolve conflicting histories before combining them. Do not count another task's unresolved item as a defect in the current model. Give independent reviewers only the frozen candidate, scope and studies until they return their blind findings.

1. Record the build, first detector, observed defect, escape mechanism, evidence and retest in the task log. Keep causes that still need proof explicit. Check the new maintenance signals on append. Preserve previous events and first detection. Record versions of the skills actually used in the task checkpoint or review record.
2. Reproduce a new miss, repeat or false alarm. Test a narrow change against the failing example, a valid control and relevant siblings. Use a prescribed independent view if the failure cannot be measured reliably. Keep unproven changes out of acceptance rules.
3. On main, apply demonstrated routine improvements to the responsible skill or diagnostic, update its version and test the existing workflow. For a restricted branch, include the case ID, proposed change and paired tests in its existing checkpoint. At the next authorized main maintenance session, process these items with the shared findings. Never modify a gate to clear a submission. Keep a short trace of the motivating case IDs with changes.
4. At handoff report genuine blockers, limits and required approval. Keep routine discovery, corrections and retests internal. Do not ask Max to operate the tools or schedule recurring audits. This workflow runs during project work. It installs no background service.

## Publishing an approved delivery

1. Confirm Max authorized publication of the exact accepted candidate. Keep unapproved, WIP, checkpoint-only and `sandbox/*` branches local unless Max explicitly authorizes an exception. The finisher commits locally only. Never push development history or merge a delivery into main.
2. In a clean isolated checkout create the queue's `proto/<slug>` at current main. Copy an explicit list of approved assets, manifests, locked packet, reproducible source, SOURCES, review and compact final evidence. Preserve approved bytes, all required approval views and limitations. Keep superseded passes, render sweeps, revision directories, private studies and files >= 50 MiB out of GitHub. Record retained evidence in the review digest map. Keep any task-specific rebuild inputs under the task directory.
3. Run the normal finisher dry run and local receipt commit, then `python tools/proto/verify_assets_repo.py`. Check the new receipt inventories and compare asset hashes to the approved originals. Run `python tools/proto/check_publication.py --id <slug> --commit HEAD` on the final commit. It checks the single parent, scope, receipt, evidence and size. Inspect the file list and total size manually. Automated checks cannot grant Director approval.
4. Verify origin/main matches the reported base. Push only the checked SHA to the named destination with `git push --no-follow-tags origin <checked-sha>:refs/heads/proto/<slug>`. Stop on divergence. Never force an update without separate authorization. Verify remote hashes and local receipt discovery with `python tools/proto/start_next_task.py --dry-run --no-fetch --json`. Keep active dependent worktrees intact.

## Session effort

### Escalate for a reason

- Use the lowest sensible level for the next decision. Known rebuilds, checks, contact sheets and receipt work do not need premium reasoning. When a batch lacks an approved master, solve the first example in a focused session first. Do not repeat an uncertain artistic choice across a family.
- **Extra High** is for difficult interpretation, topology, architecture or diagnosis. Start there for a genuinely hard signature component. Switch to normal execution once the strategy is clear.
- **Max**, if offered, is for one consequential unresolved problem after an Extra High attempt and an independent critique leave conflicting plausible answers. State the evidence, the decision and its impact. Try one bounded investigation.
- **Ultra**, if offered, is exceptional. Recommend it only for a project-wide or costly-to-reverse decision still unresolved after the narrower investigation, with enough evidence for a better answer. Explain the benefit and ask Max before spending that exceptional effort. Never use either highest setting as a default for bulk production.
- Missing references, tools or measurements call for better inputs. Repeating the same reasoning at higher effort cannot supply them. If labels differ, use the closest available option and state it. Never claim a setting you cannot verify.

### Keep the production budget under control

One slice per session for single-agent execution. Under `B08` Directed Production (`$exterior-director`), one supervisor conversation may coordinate sequential slices across a continuous chat with Max while keeping **every modeling worker bounded to one slice per fresh isolated subagent** and **every visual/integration reviewer in a separate fresh read-only subagent** (still no standing pool of agents). The supervisor is the sole writer of `exterior_project.json`, preserves cumulative `completed_passes` across fresh workers and recovery (never resetting pass caps), and records both requested and observable actual `model` / `reasoning_effort` settings—surfacing any unavailable configuration before substituting another.

Spend the first substantial effort on the assumption most likely to invalidate the work. Use local comparisons and short deterministic tests while iterating. Run the full required suite on the integrated candidate. Repeat only affected checks while inputs remain demonstrably unchanged. Give reviewers only the relevant references and frozen candidate, using High for ordinary critique and Extra High for genuinely ambiguous signature forms. No standing pool of agents.

Persistent work has a named inventory, pass cap and exit test. After two attempts at the same defect without new visual evidence or measurable progress, stop that loop, diagnose the missing input or change strategy. Record a short checkpoint if blocked. Never fill time with adjacent infrastructure. Record actual usage only if available. Avoid speculative token estimates, and never interpret a long running tool as a reason to escalate reasoning.
