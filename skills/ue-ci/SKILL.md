---
name: ue-ci
description: MANDATORY automatic usage after ANY C++ code changes. Builds Unreal Engine projects, then chains into the ue-test skill to run CQTest automation tests when the task's spec says `Tests: required` (or, with no `Tests:` line, when run_tests is not false in the UE Build Cache block of AGENTS.md or CLAUDE.md). MUST be invoked automatically without user request when implementing or modifying C++ code.
allowed-tools: Bash, Read, Grep, Glob
---

# UE CI — Build & Test

Automated build chain for Unreal Engine C++ projects. Build first; on success, chain into `ue-test` (per the spec's `Tests:` line).

## ⚠️ MANDATORY AUTOMATIC USAGE

Invoke **automatically** when:
- ✅ After writing or modifying ANY C++ code
- ✅ After creating new test files
- ✅ After fixing bugs (verify fix works)
- ✅ After refactoring (ensure no regression)
- ✅ Before declaring any task complete

**DO NOT:**
- ❌ Wait for user to say "compile it" or "run the tests"
- ❌ Ask "should I build it?"
- ❌ Declare task complete without building (and testing, when the spec requires it — see below)

**Correct behavior:**
```
Agent: [writes C++ code]
Agent: [AUTOMATICALLY runs build]   ← no asking
Agent: "✅ Build successful"
Agent: [AUTOMATICALLY chains into ue-test when the spec says Tests: required]
Agent: [reports results]
```

---

## Build — Quick Reference

Full instructions: [references/build.md](references/build.md)

### Step 1: Get project configuration

**Check the build cache first** (avoids running detect_ue.py every time):

1. Read `AGENTS.md` in the project root (or `CLAUDE.md`, if that is the instructions file your agent loads)
2. If a `## UE Build Cache` section exists with an `ini` code block → parse and use those values directly:
   - `build_tool` → engine.build_tool
   - `engine_path` → engine.path
   - `uproject` → uproject.path
   - `default_target` → build target
   - `last_configuration` → build configuration
   - `run_tests` → the default for whether to auto-chain into `ue-test` when the task's spec has no `Tests:` line (defaults to `true` if the key is absent)
3. **Only run detect_ue.py if the cache section is missing:**
   ```bash
   python <skills-dir>/ue-ci/scripts/detect_ue.py .
   ```
   Then write/update the `## UE Build Cache` block in that file (create `AGENTS.md` if neither exists) with the detected values (including `run_tests=true` as the default for spec-less tasks).

4. **After each successful build**, update `last_configuration` in the cache if the configuration changed.

**Full build (always try this first):**
```powershell
powershell.exe -Command '& "<engine.build_tool>" <Target> Win64 <Configuration> -Project="<uproject.path>" -WaitMutex -FromMsBuild'
```

**If full build fails with `Unable to build while Live Coding is active`:**
- Changed files are **`.cpp` only** → run Live Coding compile (see [references/build.md](references/build.md) Step 4b)
- Changed files include **`.h`** → tell user: *"Header changes require a full rebuild — please close the editor"*

**Live Coding compile (`.cpp`-only, editor open):**
```powershell
powershell.exe -Command '& "<engine.build_tool>" -Target="<Target> Win64 <Configuration> -Project=""<uproject.path>""" -LiveCoding -LiveCodingModules="<engine.path>/Engine/Intermediate/LiveCodingModules.json" -LiveCodingManifest="<engine.path>/Engine/Intermediate/LiveCoding.json" -WaitMutex -LiveCodingLimit=100'
```

**Target selection:** Use `default_target` from cache, or `targets.available_targets` from detection. Never build a plugin name directly — build the main project target which includes the plugin.

**Configuration:** Use `last_configuration` from cache to enable incremental builds.

---

## Testing — Chaining into `ue-test`

After a successful build, look for a `Tests:` line in the task's spec (the issue, plan or task description you are working from), then decide:

- **`Tests: required`** → invoke the `ue-test` skill to run CQTest automation tests.
- **`Tests: skip`** → skip testing, report the build result, and note "tests skipped: spec says `Tests: skip`". `run_tests` is not consulted.
- **No spec, or no `Tests:` line** → `run_tests` from the cache decides: `true` or absent → invoke `ue-test`; `false` → skip and note "tests skipped due to `run_tests=false`". Don't ask the user again this session — the flag is the opt-out.

This split exists because the boot cost of `UnrealEditor-Cmd.exe` (asset registry scan, module init — paid even in headless `-nullrhi` mode) is inherent to UE's Automation Testing Framework, not something `ue-ci` itself controls. Splitting testing into its own skill makes it a single flag flip to opt out, rather than a per-task verbal request.

To run or write tests directly regardless of the flag, invoke `ue-test` explicitly.

---

## Optional: Module Map Verify

If the `ue-module-map` skill is installed, invoke `ue-module-map verify` after a successful build to catch stale architecture cards. Drift is a WARN, not a build blocker. Without that skill, skip this step.

---

## Reference Files

- [references/build.md](references/build.md) — Full build detection, target selection, error parsing

For writing or running CQTest tests, see the `ue-test` skill.
