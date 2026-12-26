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
