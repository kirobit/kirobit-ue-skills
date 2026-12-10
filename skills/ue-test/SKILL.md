---
name: ue-test
description: Runs and writes CQTest automation tests for Unreal Engine C++ projects (TEST macro, TEST_CLASS macro, latent actions). Automatic usage after a successful ue-ci build when the task's spec says `Tests: required` (or the spec has no Tests line and run_tests is not false in AGENTS.md's UE Build Cache block). Also invoke before writing any test code to pick the right test type.
allowed-tools: Bash, Read, Grep, Glob
---

# UE Test — CQTest Automation

Writes and runs CQTest automation tests for Unreal Engine C++ projects. Chained automatically by `ue-ci` after a successful build.

## ⚠️ AUTOMATIC USAGE

Invoke **automatically** when:
- ✅ `ue-ci` just finished a successful build and the spec says `Tests: required` — or the spec has no `Tests:` line and `run_tests` is not `false` in AGENTS.md's `## UE Build Cache` block
- ✅ Before writing test code (read Quick Select below to pick the right test type)
- ✅ As part of the TDD red-green cycle, for `Tests: required` tasks

**Opt-out:** `Tests: skip` in the spec, or `run_tests=false` in AGENTS.md's `## UE Build Cache` block when the spec has no `Tests:` line, stops `ue-ci` chaining into this skill. If the user explicitly asks to run or write tests anyway, do it — the spec and the flag only control the automatic post-build chain, not explicit requests.

**DO NOT:**
- ❌ Write tests using `IMPLEMENT_SIMPLE_AUTOMATION_TEST` (use CQTest macros — `TEST` / `TEST_CLASS`)
- ❌ Use `AreEqual()` with floats — blocked by `static_assert`. Use `IsNear(expected, actual, KINDA_SMALL_NUMBER)`
- ❌ Ask "should I run the tests?" when the automatic-chain conditions above are met — just run them

---

## TDD Workflow (MANDATORY for `Tests: required` tasks)

1. Write tests FIRST
2. Build (`ue-ci`) → run tests → confirm RED (failing)
3. Implement feature
4. Build (`ue-ci`) → run tests → confirm GREEN (passing)
5. Only then declare success

See [references/TDD_WORKFLOW.md](references/TDD_WORKFLOW.md) for full methodology.

---

## Test — Quick Select

| Scenario | Macro |
|---|---|
| Simple logic/assertions | `TEST` |
| Grouped tests with Setup/Teardown | `TEST_CLASS` |
| Actor spawning/lifecycle | `TEST_CLASS` + `FActorTestSpawner` |
| Animation testing | `TEST_CLASS` + hand-rolled `FTimeline`/`UAnimInstance` (no CQTest built-in) |
| Input testing | `TEST_CLASS` + `FInputTestActions` (requires `CQTestEnhancedInput` plugin) |
| Network/PIE testing | `TEST_CLASS` + `PIENetworkComponent` |
| Map-based testing | `TEST_CLASS` + `MapTestSpawner` |

Full writing guide: [references/test-writing.md](references/test-writing.md)

**Run tests:**
```bash
python <skills-dir>/ue-test/scripts/run_ue_tests.py .
python <skills-dir>/ue-test/scripts/run_ue_tests.py . Game.MyFeature
```

The default filter is `Game.` (every project test). Keep the trailing dot: a bare `Game` also matches engine tests and the run exits 255.

This launches `UnrealEditor-Cmd.exe` headless (`-nullrhi -unattended -nosplash -nopause`) — no GUI window opens, but the process still pays a full engine-boot cost (asset registry scan, module init) each run. That cost is inherent to UE's Automation Testing Framework (`EditorContext`), not specific to CQTest.

---

## Reference Files

- [references/test-writing.md](references/test-writing.md) — CQTest macros, examples, assertions
- [references/test-running.md](references/test-running.md) — Runner script, output parsing, reporting
- [references/TDD_WORKFLOW.md](references/TDD_WORKFLOW.md) — Full TDD methodology and patterns
- [references/cqtest-framework.md](references/cqtest-framework.md) — TEST/TEST_CLASS deep dive
- [references/test-types.md](references/test-types.md) — Actor, Animation, Input, Network, Map test examples
- [references/test-components.md](references/test-components.md) — ActorTestSpawner, MapTestSpawner, etc.
- [references/latent-actions.md](references/latent-actions.md) — FWaitUntil, FWaitDelay, FRunSequence
- [references/best-practices.md](references/best-practices.md) — Naming, independence, common pitfalls
