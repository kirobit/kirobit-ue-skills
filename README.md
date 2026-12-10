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

### A bug that passes your PIE test

Asked for a weapon pickup, an agent follows the common advice to prefer soft references and writes this:

```cpp
// WeaponPickup.h
UPROPERTY(EditDefaultsOnly)
TSoftObjectPtr<UStaticMesh> PickupMesh;

// WeaponPickup.cpp
void AWeaponPickup::BeginPlay()
{
	Super::BeginPlay();
	MeshComponent->SetStaticMesh(PickupMesh.Get());
}
```

It compiles, and it works in PIE after you open the mesh in the editor. In a fresh editor session or a packaged build, the pickup has no mesh. `Get()` only returns an asset that is already in memory, and nothing ever loads this one.

`ue-core` runs `check_code_style.py` on every file the agent changes, and the checker reports it:

```text
WeaponPickup.h:25: WARN: soft pointer 'PickupMesh' has no load site in WeaponPickup.cpp -- Get() never loads, so it stays null at runtime; add RequestAsyncLoad (or LoadSynchronous with a comment saying why a hitch is fine), unless another class loads it
```

The agent then applies the load-site rule from `ue-core`. It loads the asset asynchronously, keeps the handle, captures `this` as a weak pointer, and fails loudly when the mesh is unset:

```cpp
void AWeaponPickup::BeginPlay()
{
	Super::BeginPlay();

	if (!ensureAlwaysMsgf(!PickupMesh.IsNull(), TEXT("PickupMesh is not set on %s"), *GetName()))
	{
		return;
	}

	TWeakObjectPtr<AWeaponPickup> WeakThis(this);
	MeshLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		PickupMesh.ToSoftObjectPath(),
		[WeakThis]()
		{
			if (WeakThis.IsValid())
			{
				WeakThis->MeshComponent->SetStaticMesh(WeakThis->PickupMesh.Get());
			}
		});
}
```

The checker passes this version. Then `ue-ci` builds the project, and `ue-test` runs the tests.

### More bugs that pass PIE

A script can't see these two. `ue-core` teaches the agent the rule before it writes the code.

| Bug | What you see | The rule the agent follows |
|---|---|---|
| A timer or async-load callback holds a `TWeakObjectPtr` to an actor from a pool, and the pool reuses that actor before the callback fires. | No crash and no log. The effect lands on the wrong actor. | Capture a generation number with the weak pointer, and check that it still matches inside the callback. |
| A `SetTimer` lambda captures raw `this`. | Fine in normal play. A crash after a level change, with `FTimerManager::Tick` in the callstack. | Use `CreateWeakLambda` or `CreateUObject`, and call `ClearAllTimersForObject(this)` in `EndPlay`. |

## What ue-core teaches the agent

The checker covers the mechanical rules. Most of `ue-core` is knowledge the agent reads before it writes Unreal C++:

- **Validation that fails loudly.** It matches the macro to the failure: `ensureAlwaysMsgf` for programmer errors, `ensure` for recoverable ones, `verify` when the expression has a side effect, and a logged `if` for bad input. A quiet `return` hides the bug, and `check()` disappears in Shipping.
- **Which pointer to use.** A table covers `TObjectPtr`, `TWeakObjectPtr`, `TSoftObjectPtr`, `TSoftClassPtr`, `TSubclassOf` and `TSharedPtr`, plus the rule that every soft pointer needs a load site.
- **18 bugs found in real projects.** Each entry gives the symptom, what triggers it and the fix. They include a delegate bound in the constructor, `BeginPlay` order across actors, writing to the class default object instead of the instance, a property that never replicates, an RPC on an actor the client doesn't own, a `BindWidget` name mismatch and a subsystem with the wrong lifetime.
- **An architecture gate for every new class.** It checks four things before the agent writes a line: the class type, whether the class is too shallow to exist, module boundaries, and GAS and Character Movement constraints. The result is PASS, WARN or BLOCK.
- **References the agent opens when it needs them.** They cover `UPROPERTY` and `UFUNCTION` specifiers, delegates, containers, `Algo`, `ParallelFor`, `ON_SCOPE_EXIT`, Gameplay Tag filters and `FName` dropdowns.

`check_code_style.py` enforces the rules a script can check. These include braces on every `if`, `UPROPERTY` on `UObject*` members, no `TSharedPtr` on a `UObject`, `GENERATED_BODY()` over the legacy macros, `.generated.h` as the last include, the own header as a `.cpp` file's first include, no `BlueprintReadWrite` on private members, deep nesting, the CQTest guard, `check()` and soft pointers with no load site.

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
