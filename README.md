<div align="center">
  <h1>kirobit-ue-skills</h1>
  <p><b>Make your coding agent build, test and debug Unreal Engine 5 C++.</b></p>
  <p>
    <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT license">
    <img src="https://img.shields.io/badge/Unreal%20Engine-5.8-313131?style=flat-square&logo=unrealengine" alt="Unreal Engine 5.8">
    <img src="https://img.shields.io/badge/agents-Claude%20Code%20%7C%20Codex%20%7C%20Cursor%20%7C%20Gemini%20CLI-6f42c1?style=flat-square" alt="Agents: Claude Code, Codex, Cursor, Gemini CLI">
  </p>
  <p>
    <a href="#install">Install</a> ·
    <a href="#using-the-skills">Usage</a> ·
    <a href="#feedback">Feedback</a> ·
    <a href="https://x.com/kirobitely">X</a>
  </p>
  <p>English · <a href="README.zh-CN.md">简体中文</a></p>
</div>

Agent skills for Unreal Engine 5 C++. With them, your coding agent builds the project after each change, runs CQTest tests, debugs runtime bugs from logs and tests, and writes Unreal C++ that compiles on the first build.

I wrote these skills while making an Unreal Engine 5 game, and I use them every day. They work with Claude Code, Codex, Gemini CLI, Cursor and any other agent that reads `SKILL.md` skills.

## What it catches

An agent wrote this component. It compiles, and it is wrong in four places:

```cpp
// InventoryComponent.h
private:
	UItemData* EquippedItem;
	TSharedPtr<UItemData> CachedItem;

// InventoryComponent.cpp
void UInventoryComponent::AddItem(UItemData* Item)
{
	check(Item);
	if (!Item) return;
	EquippedItem = Item;
}
```

`ue-core` runs `check_code_style.py` on every file the agent changes. Each finding names the rule and the reason, so the agent fixes the cause:

```text
InventoryComponent.h:16: FAIL: raw UItemData* member 'EquippedItem' without UPROPERTY -- invisible to the garbage collector, so it dangles once the object is collected; use UPROPERTY() TObjectPtr<UItemData> (owning) or TWeakObjectPtr<UItemData> (non-owning)
InventoryComponent.h:17: FAIL: TSharedPtr<UItemData>: a UObject is owned by the garbage collector, and a refcount on top of it leaks or double-frees -- use UPROPERTY() TObjectPtr<> to own it, TWeakObjectPtr<> to observe it
InventoryComponent.cpp:6: FAIL: control-flow body without braces -- always use Allman braces, even for one statement: a line added later under a braceless if silently runs unconditionally
InventoryComponent.cpp:5: WARN: check()/checkf() compiles out of Shipping, so the validation silently vanishes in the build where failures are hardest to debug -- use ensureAlwaysMsgf (or a logged if/return for bad input)
```

Then `ue-ci` builds the project, and `ue-test` runs the tests.

## Why these skills exist

Coding agents make the same four mistakes in Unreal:

1. **They don't build.** The agent edits C++ and reports that it is done. `ue-ci` builds after every C++ change, and it uses Live Coding when the editor is open.
2. **They don't test.** CQTest has little documentation. `ue-test` writes CQTest tests, runs them headless and reads the results. It also handles the exit codes the test runner returns when nothing failed.
3. **They guess at bugs.** `ue-debug` traces the object's lifecycle and ranks the possible causes. It proves one cause with tagged logs or a failing test, then removes its logging.
4. **They write Unreal C++ that looks right and is wrong.** Common cases are a soft pointer that is never loaded, a raw `UObject*` member without `UPROPERTY`, and a `check()` that Shipping builds compile out. `ue-core` and `ue-architecture` catch these before the agent writes the code, and `check_code_style.py` catches them after.

## Requirements

- Windows
- Python 3
- An Unreal Engine 5 C++ project. I test the skills on Unreal Engine 5.8.

## Install

Claude Code:

```bash
/plugin marketplace add kirobit/kirobit-ue-skills
/plugin install kirobit-ue-skills@kirobit-ue-skills
```

Codex, Gemini CLI, Cursor and other agents:

```bash
npx skills@latest add kirobit/kirobit-ue-skills
```

To install by hand, copy the folders in `skills/` into your agent's skills folder, for example `<project>/.claude/skills/` or `<project>/.agents/skills/`.

## First run

You don't need to configure the build. On its first build, `ue-ci` finds your engine, your `.uproject` file and your build target. It writes them to a `## UE Build Cache` block in your project's `AGENTS.md`, or in `CLAUDE.md` if your project has no `AGENTS.md`:

```ini
build_tool=<EngineRoot>\Engine\Build\BatchFiles\Build.bat
engine_path=<EngineRoot>
uproject=<ProjectRoot>\MyGame.uproject
default_target=MyGameEditor
last_configuration=Development
run_tests=true
```

Set `run_tests=false` to stop the test run that follows each build.

### Set up CQTest once

Tests need the CQTest module in your game module. CQTest has no Shipping or Test binaries in an installed engine, so link it only in the other configurations. Add this to `<YourGame>.Build.cs`, and rename `MYGAME` to your module name:

```csharp
bool bWithCQTest = Target.Configuration != UnrealTargetConfiguration.Shipping && Target.Configuration != UnrealTargetConfiguration.Test;
if (bWithCQTest)
{
    PrivateDependencyModuleNames.Add("CQTest");
}
PrivateDefinitions.Add("MYGAME_WITH_CQTEST=" + (bWithCQTest ? "1" : "0"));
```

`ue-test` wraps every test file in `#if MYGAME_WITH_CQTEST`. Once the definition exists, `check_code_style.py` fails any test file that includes CQTest without that check.

### Connect the unreal-api MCP server

This step is optional. Connect the [unreal-api MCP server](https://github.com/codeturion/unreal-api-mcp). With it, `ue-core` looks up Unreal function signatures and `#include` paths instead of guessing them.

## Using the skills

Ask your agent for the change in plain words. You don't need to name a skill. For example:

```text
Add a stamina component to the player character. Sprinting drains it, and it refills after two seconds of walking.
```

The agent then loads the skills in this order:

```mermaid
flowchart LR
  A[ue-architecture: where the code lives] --> B[ue-core: C++ rules and style check]
  B --> C[ue-ci: build]
  C --> D[ue-test: run CQTest]
  E[ue-debug: bug report] --> B
```

| Skill | When it starts | What it does |
|---|---|---|
| [`ue-architecture`](skills/ue-architecture/SKILL.md) | On its own, before the agent designs a new class or system. | Decides where a feature lives: component, subsystem, actor or GAS, and who owns which data. |
| [`ue-core`](skills/ue-core/SKILL.md) | On its own, before any `.h` or `.cpp` edit. | Gives the Unreal C++ rules, checks each new class before it is written, and runs `check_code_style.py` on the changed files. |
| [`ue-ci`](skills/ue-ci/SKILL.md) | On its own, after any C++ change. | Builds the project and uses Live Coding when the editor is open. Then it starts `ue-test`. |
| [`ue-test`](skills/ue-test/SKILL.md) | After a successful `ue-ci` build, or when you ask for tests. | Writes and runs CQTest tests: `TEST`, `TEST_CLASS`, actor spawners and latent actions. |
| [`ue-debug`](skills/ue-debug/SKILL.md) | When you report a crash or wrong behavior, or call it by name. | Diagnoses the bug with a lifecycle trace, ranked causes, a tagged-log repro, a fix and a cleanup. |

To call a skill by name in Claude Code, type `/kirobit-ue-skills:ue-debug`. In other agents, type `/ue-debug` or ask for the skill by name.

### Turn tests on or off for one task

`ue-ci` looks for a `Tests:` line in the task you give it, such as the issue, plan or prompt:

- `Tests: required` runs the tests after the build.
- `Tests: skip` skips them.

With no `Tests:` line, `ue-ci` follows `run_tests` in the build cache.

## Design choices

- **Epic's naming standard.** Agents learned Unreal from code that uses it. With a house style, the agent keeps writing Epic names anyway, and you fix them by hand. In a project with its own convention, `ue-core` follows the surrounding code.
- **Comments say why, never what.** A comment that justifies a workaround goes stale. The next agent then reads it as permission to keep the workaround.
- **Only what the model doesn't already know.** The skills have no tables comparing `TArray` and `TMap`. `ue-core` keeps the mistakes models still make, such as relying on `check()` in Shipping, never loading a soft pointer, or expecting CQTest in a Shipping build.
- **A script checks the mechanical rules.** Each finding from `check_code_style.py` names the rule and its reason, so the agent fixes the cause instead of the symptom.

## Perforce and git

The skills work with both. On Perforce, `ue-core` also stops the agent from changing CRLF line endings to LF, which makes every line show as changed in `p4 diff`. It ships `replace_keep_eol.py` to edit files without that change.

## Coming next

Wave 2 adds planning, implementation and review: `ue-plan`, then `ue-implement`, then `ue-review`. It also adds `ue-module-map`, which keeps one architecture card per system so the agent reads the card instead of searching your code with grep. The skills in this repo already call the wave 2 skills when you install them.

Follow along on X: [@kirobitely](https://x.com/kirobitely)

## Feedback

Try the skills on your own project and tell me what happened. Each report shows me a mistake the skills don't catch yet.

- [Report a bug](https://github.com/kirobit/kirobit-ue-skills/issues/new?template=bug_report.yml) when a skill does the wrong thing or a script fails.
- [Give skill feedback](https://github.com/kirobit/kirobit-ue-skills/issues/new?template=skill_feedback.yml) about a mistake the agent still makes, or a rule to add or drop.
- [Start a discussion](https://github.com/kirobit/kirobit-ue-skills/discussions) to ask a question or share what you built.

To propose a change to a skill, read [CONTRIBUTING.md](CONTRIBUTING.md) first. The skills are exported from my own project, so changes go through an issue.

## Credits

- [Matt Pocock](https://github.com/mattpocock/skills), whose knowledge and experience of working with AI coding agents shaped how I get better results from them.
- Lauren Tan's talk "All Code Is Slop", for the rule that comments say why, never what.

## License

MIT
