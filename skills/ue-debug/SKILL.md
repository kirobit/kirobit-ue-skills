---
name: ue-debug
description: Diagnosis loop for Unreal Engine runtime bugs — lifecycle trace, ranked hypotheses, tagged-log repro, fix, cleanup. Use when the user reports a UE runtime bug, crash, or wrong behavior, or types /ue-debug. In a UE project, prefer this over a generic bug-diagnosis skill.
argument-hint: "[symptom] — optional one-line description of the bug"
---

# UE Debug

A discipline for UE runtime bugs: logic bugs, wrong behavior, crashes. Follow the stages in order. The dev is stopped three times, and each stop blocks: **intake**, each **repro request**, and the **fix yes/no**. Everything else runs AFK.

**Out of scope:** performance regressions (use a profiling workflow: Unreal Insights, `stat` commands) and build/compile errors (`ue-ci`).

## Trace-first guard

A trace or checklist hit is a **hypothesis**, never a verdict. Before any fix, it needs a **confirming signal**:

- a tagged log line,
- a test that goes red, or
- provably conclusive code evidence, such as "no load site exists anywhere in `Source/`".

"This looks like the soft-pointer mistake" is a hypothesis until one of these confirms it.

---

## Stage 1 — Intake *(blocking)*

Ask **one batched message** covering:

- **Symptom:** what the dev sees, plus the exact error text or callstack.
- **Repro steps.**
- **Expected vs actual.**
- **Context:** PIE, standalone, or packaged; net mode (standalone / listen / client / dedicated).
- **When it started:** a recent change, CL, or commit, if known.

Skip anything the dev already gave. For a crash, also read the callstack from `Saved/Crashes/<latest>/` and the tail of `Saved/Logs/<Project>.log` before asking, so you only ask for what you couldn't find.

**Done when** you can restate the symptom, the repro, and the expected behavior in one sentence each.

---

## Stage 2 — Lifecycle trace

Identify the **suspect object**: the variable, actor, component, widget, or asset whose state is wrong. Trace it statically through its lifecycle, citing `file:line` at each step:

1. **Creation:** constructor, `SpawnActor`, `NewObject`, `CreateWidget`, CDO defaults.
2. **Load:** hard vs soft reference; where the load happens (async or sync), if it happens at all.
3. **Ownership / GC:** who holds it, whether through `UPROPERTY`, a `TWeakObjectPtr`, or a raw pointer; its outer; pooling.
4. **Replication:** `bReplicates`, `DOREPLIFETIME`, RPC ownership. Skip this step when the net mode is standalone.
5. **Destruction:** `EndPlay`, `Destroy`, level unload, subsystem `Deinitialize`; timers and delegates that outlive it.

When a Blueprint graph is involved and a live editor MCP connection is available (e.g. `unreal-mcp`), read the graph through it. Do not edit it.

Then scan `ue-core/references/common-mistakes.md` by its **Symptom:** lines. Each entry whose symptom matches the intake is a candidate.

**Done when** all five lifecycle steps are cited or explicitly marked n/a, and every matching checklist entry is noted.

---

## Stage 3 — Hypotheses

Write **3–5 ranked hypotheses**. Each one must be **falsifiable**, in this form: "If X is the cause, then <signal> will show <value>."

Show the list to the dev. This does not block: proceed with your ranking unless they re-rank.

---

## Stage 4 — Confirm

Climb the **loop ladder**. Take the first rung that can reach the bug's code path, and don't force a lower rung when the scenario needs gameplay.

| Rung | Loop | Use when |
|---|---|---|
| a | **CQTest** via `ue-test`: a test that goes red on this bug | The code path is reachable without a world or PIE. |
| b | **Editor PIE** via a live editor MCP (e.g. `unreal-mcp`): start PIE → exercise → read log entries filtered by the session tag → stop PIE | An editor MCP connection is live and the repro needs no human input. |
| c | **Instrumented HITL repro** *(blocking)*: add probes, ask the dev to repro, read the log | Otherwise. |

### Probe convention

- **Tag:** pick one per-session tag, `[UEDBG-<4hex>]` (for example `[UEDBG-7c1e]`).
- **Line shape:** each probe is
  ```cpp
  UE_LOG(LogTemp, Warning, TEXT("[UEDBG-7c1e] <site>: obj=%s frame=%llu ..."), *GetNameSafe(Obj), GFrameCounter);
  ```
  In a networked context, also log the net role (`GetLocalRole()`).
- **Placement:** put probes only inside `.cpp` function bodies, so Live Coding (Ctrl+Alt+F11) applies them without closing the editor. Header changes need a full rebuild.
- **Coverage:** each probe maps to a prediction from Stage 3. Place them at the boundaries that tell the hypotheses apart.
- **Checkout:** on Perforce, open files for edit first (`p4 edit`), per the project's `AGENTS.md`/`CLAUDE.md` if it documents a convention; on git, nothing to do. Record which files were opened **only** for probes.

### Repro request *(blocking)*

Send the dev a numbered checklist:

1. Live Coding compile (Ctrl+Alt+F11).
2. The repro steps from intake.
3. Reply `done`.

Then grep the tag in `Saved/Logs/<Project>.log`, or use `GetLogEntries` when the editor is connected.

Each round either **confirms** one hypothesis or **falsifies** some. Move probes and repeat until one hypothesis is confirmed.

**Done when** exactly one hypothesis has a confirming signal (see the guard) and you can quote it.

---

## Stage 5 — Fix + regression test

### Fix yes/no *(blocking)*

This is the single approval stop for the fix. Present:

- the confirmed root cause, with its signal **quoted** (the log line, the red test, or the `file:line` evidence). With no quotable signal you are still in Stage 4: present the next probe, not a fix,
- the proposed fix and the files it touches,
- the regression-test seam, or "no seam", and
- whether the fix is **small** or **structural**.

The dev answers yes or no.

### Handoff

- **Small / local fix:** apply it: `ue-core` → edit → `ue-ci`. (If the `ue-implement` skill is installed, hand it the confirmed root cause plus the approved fix instead.)
- **Structural fix** (new class, changed ownership, or a cross-system change): stop here. Run `ue-architecture` on the design with the root cause as input, and agree the plan with the dev before editing (or hand to `ue-plan`, if installed).

### Regression test

Write a CQTest via `ue-test` **before** the fix, but only where a **correct seam** exists: one that exercises the real bug pattern as it happens at the call site. If no correct seam exists, record "no seam" as a finding. That goes into Stage 6's prevention note.

**Done when** the original repro no longer reproduces (re-run the Stage 4 loop), and the regression test passes or "no seam" is recorded.

---

## Stage 6 — Cleanup + prevention

1. **Cleanup gate:** grep `Source/` for the session tag. It must return **zero hits**.
2. **Revert:** revert every file that was opened only for probes.
3. **Prevention:** answer "what would have prevented this?"
   - If it is a new failure mode, add an entry to `ue-core/references/common-mistakes.md` that includes a **Symptom:** line.
   - If no correct seam exists, or the ownership is tangled, flag it as an architecture follow-up.

### Final summary

The final summary gives:

- the root cause and the signal that confirmed it,
- the fix, or the path it was handed to,
- the regression test, or "no seam",
- the cleanup grep command and its zero-hit result, and
- the prevention note.
