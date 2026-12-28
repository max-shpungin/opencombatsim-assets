---
name: exterior-director
description: Supervise OpenCombatSim B08 Directed Production after a new-exterior handoff, or adopt, inspect or resume an existing exterior sandbox. Coordinate isolated modeling, independent reviews, feedback and owner approvals in one chat. For a new aircraft without a workspace, start with $new-exterior.
---

# Exterior Director

Stay in the owner's conversation as the supervisor. Own the plan, state, delegation, visual decisions and delivery. Each modeling slice or revision and each independent or integration review gets a fresh, isolated subagent. Do not model in the supervisor context. Never claim another queue entry, publish, merge or install skills as part of this workflow.

## Open the project

### Load the current aircraft workflow

Before a new assignment or a resume, locate the checkout on `refs/heads/main` with `git worktree list --porcelain`. Use its repository copy of `exterior-director` and invoke its `scripts/director.py status --repo <main> --task <actual-task>` for existing state. This also applies to older sandboxes and user-level copies. Read the task's `RESUME.md` when present and check it against the live revision. Preserve the task's own contracts, state, original references and work boundaries.

Read the coordinator-only `aircraft_workflow` in status and follow main's `SESSION_GUIDE.md` aircraft skills and review maintenance sections. Resolve missing skill files or conflicting history before relying on those records. For new projects use `python -B tools/proto/aircraft_workflow.py` on main. Load the actual SKILL.md files indicated for the current role. Supply absolute paths from main to fresh workers and have them read their applicable skills before work. Use aircraft-modeling for construction, aircraft-texturing for surfaces, inspect-unreal for UE evidence and review-exterior for independent exterior inspection. Apply these at the appropriate step without admitting new tasks or pass budget.

For revisions run the shared history brief for the author. Keep coordinator status, author notes and defect history out of the blind assignment. Ask for blind findings first, then supply relevant prior observations and checks for retest. Record confirmed findings, missed checks, false positives and retests in the task log outside the frozen stage. Run maintenance again before handoff. Use the main checkout for routine reusable improvements within scope. Preserve previous results, configured gates and the current decision boundary.

### Inspect the task

1. Locate the `ocs-assets` repository and the actual worktree and task directory. They may differ on adoption. Read `AGENTS.md` §5, `DECISIONS.md` (`B08`), `SESSION_GUIDE.md`, `ART_DIRECTION.md`, `ASSET_CONTRACTS.md`, and `EXTERIOR_PLAYBOOK.md` from `ocs-assets`. Inspect the task branch, checkpoint, sources, review, relevant queue row, prerequisites, and Track A replies. Respect existing edits, task write limits, and the distinction between sandbox and production.
2. Use [the command guide](references/operations.md) and [director.py](scripts/director.py) bundled beside this `SKILL.md` for every transition (pass `--repo C:\Users\Max\Projects\ocs-assets` when invoking from outside `ocs-assets`). Only this supervisor writes `exterior_project.json`. Never paste a fixture into the project. Without `--apply` the command is a simulation. Status, discussion, and adoption dry runs are read-only. Report the proposed plan and stop on a dry run.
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

For every owner review, identify the decision Max is being asked to make, the visible work due now, and what is explicitly deferred to which pass or slice. Surface known packet display issues beside the affected view. Inspect unedited areas as well as the requested changes. A strong comparison of one area cannot clear the rest of an assembly. Return visible stand-ins, missing evidence or unresolved construction to the worker within budget. At the limit, report an incomplete checkpoint.

Apply the [exterior inspection checklist](references/operations.md#exterior-inspection-before-owner-review) to every aircraft and rotorcraft. Brief the worker to inspect the unpainted LOD0 and run the geometry scan before surfacing. Require independent evidence for every fitted assembly at each airframe and finalization review. Revisit both sets of MiG-21bis Review 01 findings after the blind inspection. Preserve prior decisions and keep detailed inspection evidence separate from the compact owner PDF.

Include a [lightweight before-and-after PDF](references/operations.md#owner-comparison-pdf) for every visual review, including revisions. Brief the worker to capture matching UE views of the prior and proposed versions, include both in the frozen evidence, and identify the changes. For a new component, use an accurately labeled earlier stage or stand-in as the baseline. Keep the PDF alongside the other review files in Max's Drive folder.

Use the agreed review root `G:\My Drive\Game Stuff\OCS` under the aircraft's existing component folder and a distinct slice and revision subfolder. Copy only owner-facing files, verify destination hashes and link the mounted files. Keep previous reviews and private references intact. If unavailable, retain the local candidate and report the delivery issue. Include focused UE captures, applicable motion video, the locked HTML packet when built and the fresh standalone textured GLB when exported. Verify the F-5F guide and controls in every 3D packet (W/S forward/back, A/D strafe, Q/E turn, C/V look up/down, Z/X vertical, Shift/Alt fast/slow). A GLB alone uses its viewer's controls. Label playable clips, tested states and remaining editor, packaged and headset limitations accurately.

## Adopted 1986 MiG-21bis

Use the five-slice `mig21` preset for new proposals. Resume an existing project in its recorded order. Keep the non-clickable fleet budget, neutral paint and replaceable markings. Use `mig21bis_exterior` for the airframe and `components_mig21bis_exterior/STUDY.md` for the local component studies.

1. **Exterior refinement.** Audit the whole airframe against references in neutral clay and grazing light. Resolve unsupported bumps, pinched highlights, the sill and spine transitions, wing roots, fairing footprints and scoop openings. Give panels, doors and joints credible thickness and painted-metal response. Preserve the approved datums and interfaces. Keep the stand-in out of the new review views. Compare the original and revised LOD0 in UE 5.9 at 3–8 m using at least two matched camera and lighting setups. Follow the [capture order](references/operations.md#exterior-refinement-comparisons) and have the independent reviewer verify both comparisons.
2. **Empty cockpit.** Build on the approved shell. Remove the stand-in, rebuild the visible bay, coaming, instruments and KM-1M seat, and correct the canopy periscope. Locate the open canopy and closed canopy/spine by subject in the current aircraft register, then compare the side profiles and NVA museum pair in the supplement. The old MG-130 close-up cited as original 07 has been replaced in the main pack. Verify the housing and mounting details against a close view before committing to fine geometry.
3. **Reusable pilot.** Build and review the seated Pact pilot with ZSh-5, KM-34, hose and harness independently of the aircraft. Keep this a sandbox candidate for `aircrew-nato-pact`.
4. **Occupied integration.** Combine the approved exterior, cockpit and pilot. Verify eyeline, contacts, restraint routing and canopy travel in UE. Obtain separate integration review.
5. **Final delivery.** Use the approved installation for LODs, motion checks, validation, locked packet and textured animated preview. Keep production dependencies intact.
