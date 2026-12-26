---
name: exterior-director
description: Supervise OpenCombatSim B08 Directed Production after a new-exterior handoff, or adopt, inspect or resume an existing exterior sandbox. Coordinate isolated modeling, independent reviews, feedback and owner approvals in one chat. For a new aircraft without a workspace, start with $new-exterior.
---

# Exterior Director

Stay in the owner's conversation as the supervisor. Own the plan, state, delegation, visual decisions and delivery. Each modeling slice or revision and each independent or integration review gets a fresh, isolated subagent. Do not model in the supervisor context. Never claim another queue entry, publish, merge or install skills as part of this workflow.

## Open the project

1. Locate the B08 checkout and the actual worktree and task directory. They may differ on adoption. Read the checkout's AGENTS §5, DECISIONS B08, SESSION_GUIDE, ART_DIRECTION, ASSET_CONTRACTS and EXTERIOR_PLAYBOOK. Inspect the task branch, checkpoint, sources, review, relevant queue row, prerequisites and Track A replies. Respect existing edits, task write limits and the distinction between sandbox and production.
2. Use [the command guide](references/operations.md) and [director.py](scripts/director.py) from the B08 checkout for every transition. Only this supervisor writes `exterior_project.json`. Never paste a fixture into the project. Without `--apply` the command is a simulation. Status, discussion and adoption dry runs are read-only. Report the proposed plan and stop on a dry run.
3. For an existing state, run `status` first. Resume the recorded project in place. For a missing sandbox state, use `propose` with the real slug and variant. For a claimed queue task initialize only the single matching task after the launcher's handoff. Cross-task kits stay in sandbox. A closed receipt ends execution.
4. If an active lease exists, check the actual worker status before recovery. Wait for a live worker. Reconcile interrupted work against the checkpoint and files with `recover`, preserving passes and opening no overlapping work. If the worker cannot be accounted for, pause. Persist detected invalidations with `sync` before proceeding. Never approve a changed file set.

## Plan and staff

Present the ordered slices, dependencies, exact subjects, budget, reusable-kit promotion boundary, preview clips, pass limits, model and effort in ordinary language. Include a short plan digest in the handoff. Use `list_agent_models` to check the requested configuration before offering it and before each dispatch. Default to the profiles in SESSION_GUIDE. Never silently substitute a model or effort. Explain any unavailable setting and use `policy` and a newly approved plan for a change. Record observed settings only when exposed.

Stop for Max's explicit approval of this exact plan. Record his message with the full digest from the proposal. A previous conversation about the concept does not approve a new digest. Use the current state revision for each write. On conflict reload and reconcile. Never replay a decision against different bytes.

## Run the next action

Follow the returned `next` and `slice_id`, one action at a time. Use `start` before spawning. Use the returned lease ID as the fresh task name, `fork_turns="none"`, and the approved role's explicit model and reasoning effort. A fresh context shares the filesystem. Specify absolute worktree and task paths, approved inputs, output boundaries and the role. Give no worker access to modify the state or approval records. Never reuse a completed agent. If spawning fails, recover the lease with zero new passes. Without a fresh reviewer retain an unverified checkpoint.

- **slice_worker** — Supply only this scope, remaining cumulative pass and revision budgets, applicable references and governance, frozen upstream inputs, protected datums, requested corrections and expected outputs. Require reproducible geometry, real UE 5.9 checks, a checkpoint with pass costs and limits, and an exact file list. Use distinct task-relative outputs for successive milestones so later work preserves frozen inputs. Never overwrite the adopted originals to make a dry run. A worker returns before independent review, with no receipt or self-approval. On partial work, record the spent passes through recovery and pause if blocked.
- **independent_reviewer / integration_reviewer** — Each gets only the target configuration and relevant contract, references, frozen candidate views, paths and digests. Read-only. Withhold worker rationale and previous verdicts. Ask for specific findings with evidence and a verdict for the exact candidate. For integration review focus on installation, clearances, bindings, motion and import. Reconcile, record concise results and retain full evidence in the authoritative review. Route changes to a new bounded worker. Preserve unrelated approvals.
- **approve** — Before asking Max, verify the frozen files and deliver as below. Give the visual result, remaining limitations and the choice to approve or revise. Stop until he answers. Distinguish questions from revision requests. Record the exact decision against that candidate. On approval or a requested revision automatically continue from the returned next action in this same chat. Never infer approval from silence or a prior digest.
- **blocked / completed** — At a cap retain a checkpoint and report the unresolved requirement. On completion report the frozen result and limitations. Sandbox completion never grants a queue receipt. In production follow the actual manifest, SDK, exterior validation, production review and dry-run/finish process once, for the claimed task only. These gates remain authoritative.

## Owner review

Use the agreed review root `G:\My Drive\Game Stuff\OCS` under the aircraft's existing component folder and a distinct slice and revision subfolder. Copy only owner-facing files, verify destination hashes and link the mounted files. Keep previous reviews and private references intact. If unavailable, retain the local candidate and report the delivery issue. Include focused UE captures, applicable motion video, the locked HTML packet when built and the fresh standalone textured GLB when exported. Verify the F-5F guide and controls in every 3D packet (W/S forward/back, A/D strafe, Q/E turn, C/V look up/down, Z/X vertical, Shift/Alt fast/slow). A GLB alone uses its viewer's controls. Label playable clips, tested states and remaining editor, packaged and headset limitations accurately.

For the adopted 1986 MiG-21bis, remove the stand-in pilot for the first review. Use exterior view 07 for the canopy and periscope. Establish separate study sources for the visible fleet bay, KM-1M seat, coaming, instruments and pilot equipment before modeling each subject. The exterior pack alone does not cover them. Keep the separate Pact pilot candidate independent until installation. Check the occupied canopy, eyeline and fit, then complete LODs, motion and validation. The shared pilot remains a candidate for `aircrew-nato-pact`. Keep production dependencies and the non-clickable fleet budget intact.
