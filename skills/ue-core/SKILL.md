---
name: ue-core
description: "INVOKE BEFORE writing or editing any .h or .cpp file — no exceptions. Covers: UE5 naming (Epic's coding standard), why-only comments, functions-before-variables header order, UPROPERTY/UFUNCTION specifiers, BlueprintReadWrite not allowed on private members, memory safety (TWeakObjectPtr, UPROPERTY for GC), delegate patterns, TScriptInterface GC tracking, include order, and Build.cs module lookup. When creating a NEW class: runs an Architecture Gate (type selection, depth check, module boundary, GAS/CMC constraints) and issues a PASS/WARN/BLOCK verdict before writing a line. TRIGGER when: creating new C++ headers or sources, modifying existing .h/.cpp, adding UPROPERTY/UFUNCTION, declaring delegates, or looking up which module to add to Build.cs."
---

# UE Core — C++ Foundations & Coding Standard

## ⚠️ MANDATORY AUTOMATIC USAGE

Apply **before** writing any C++ code (header or source), and when looking up modules or #include paths.

**Trigger conditions:**
- ✅ Before writing ANY new C++ header or source file
- ✅ Before modifying ANY existing C++ code
- ✅ When adding an `FName` property that should show a picker
- ✅ When adding a `FGameplayTag` property that should be filtered to a subtree
- ✅ When looking up which module to add to Build.cs
- ✅ When unsure which `#include` path to use
- ✅ Writing loops over many elements (ParallelFor, Algo)
- ✅ Needing cleanup that must run even on early return (ON_SCOPE_EXIT)
- ✅ Declaring or binding delegates

---

## Architecture Gate — New Classes Only

**Skip entirely when editing an existing file — only load this for a brand-new class or header.** Four checks (Type Selection, Depth Test, Module Boundary, GAS/CMC Constraints) end in a PASS/WARN/BLOCK verdict before writing a line. Full checklist: [references/architecture-gate.md](references/architecture-gate.md).

---

## Naming

Epic's coding standard: `PascalCase` for every type, function, member, parameter and local; `b` prefix on bools (`bIsEnabled`); type prefixes `U`/`A`/`F`/`E`/`I`/`T`/`S`. If the project already uses a different convention, match the code around you instead.

---

## Code Style Rules

- **Comments say why, never what.** Write one only for what the code cannot say: a decision and its reason, an engine constraint, a gotcha. Never restate the code, and never write a comment that justifies a workaround (a timer, a retry, a null check that hides an ordering bug): a stale comment outlives its reason, and the next agent reads it as permission to keep the bad fix. Fix the cause, or stop and tell the dev.
- **ASCII-only comments** — never use non-ASCII characters in `.h` or `.cpp` comments (no ─ U+2500, em dashes, curly quotes, etc.). Use plain ASCII: `//`, `-`, `=`, `*`. Section dividers must use `// --- Name ---` form.
- **Braces on new line** (Allman style) — always, even single-statement blocks and early-return guards. No braceless `if`:
  ```cpp
  // BAD
  if (!ptr) return;
  if (bFlag) DoThing();

  // GOOD
  if (!ptr)
  {
      return;
  }
  if (bFlag)
  {
      DoThing();
  }
  ```
- **Early returns / guard clauses** — reduce nesting instead of deep if-else, but still require Allman braces. Control-flow nesting (if/else/for/while/do/switch/try/catch nested within each other) must stay below 7 levels deep — `check_code_style.py` FAILs at depth 7, since a function needing more than 6 levels can always be flattened with a guard clause or split into a helper method
- **Function params on one line** — keep all params on one line; only break to a new line when the full declaration exceeds 250 characters, and always finish the current parameter name before breaking
- **No alignment padding** — one space before `=`, no extra spaces to align names or values across lines
- **Header order**: functions first (public/protected/private), then variables
- **Include order**: current header → engine → project → third-party
- **Forward declarations** in headers when only a pointer/reference is needed

Full reference: [references/coding-standard.md](references/coding-standard.md)

---

## Validation — Fail Loud, Never Silent

A validation failure that returns quietly (`if (!X) { return; }`, no log) is the failure mode that turns into a multi-hour debug session later — nothing marks where or why it happened. Match the macro to how serious the failure is:

- Programmer error, invariant that must never be false → `ensureAlwaysMsgf` — **not** `check`/`checkf`: those compile out of Shipping entirely, so the validation just vanishes silently in exactly the build where a silent failure is hardest to debug. `ensureAlwaysMsgf` logs loudly with a message on every occurrence, in every configuration.
- Recoverable, want execution to continue, one log is enough → `ensure`/`ensureMsgf` (fires once per call site per session)
- Expression has a side effect that must always run → `verify`/`verifyf`
- Legitimately-invalid runtime/user input → explicit `if`/return, but log it (`UE_LOG(..., Warning, ...)`) before returning

```cpp
// BAD: fails silently, no trace of why — and check() vanishes in Shipping too
if (!Target)
{
    return;
}
check(Target != nullptr);

// GOOD: fails loud in every configuration, every time
if (!ensureAlwaysMsgf(Target != nullptr, TEXT("Target was null in %s"), *GetName()))
{
    return;
}
```

---

## Automated Style Check (MANDATORY after every .h/.cpp edit)

Run on every touched file before declaring the edit done. Each finding names the rule and why it exists, so fix what it says rather than suppressing it:

```bash
python <skills-dir>/ue-core/scripts/check_code_style.py <file> [<file> ...]
```

- **FAIL** findings (exit code 1) are hard mechanical violations of the rules above (macro placement, `GENERATED_USTRUCT_BODY`/`GENERATED_UCLASS_BODY`, missing blank line between UPROPERTY/UFUNCTION pairs, `.generated.h` include order, `BlueprintReadWrite` on a private member, control-flow nesting 7+ levels deep, a `ShouldCreateSubsystem` override that skips `Super::ShouldCreateSubsystem`, an `#include "CQTest.h"` outside its `#if <MODULE>_WITH_CQTEST` guard in a module whose Build.cs defines one — see `ue-test`'s cqtest-framework reference, `TSharedPtr`/`TUniquePtr` on a `UObject` type, a braceless `if`/`else`/`for`/`while`, a raw `UObject*` member without `UPROPERTY` in a header) — fix and re-run until clean.
- **WARN** findings do not block, but read them: non-ASCII characters in comments, possible `=` alignment padding, `check()`/`checkf()` (compiles out of Shipping), and a `TSoftObjectPtr`/`TSoftClassPtr` member with no load site in the matching `.cpp` (fine when another class loads it).
- This is a regex-based mechanical checker, not a full parser — it catches what's cheap to check without false positives; it doesn't replace reading the checklist below.

**Line endings (Perforce only):** when `p4` is available, the check compares the working file with its depot revision (`p4 print`): a mismatch is a FAIL (the edit tool flattened it; resave in the depot's style), a match is clean. A new file is compared with its neighbours' depot revisions instead. On git the line-ending check is skipped. Don't mass-reformat unrelated files.

---

## Source Control — CRLF Resave Check

Use the source-control convention in the project's `AGENTS.md`/`CLAUDE.md` if it has one; otherwise detect directly (`.p4config`/`P4CONFIG`/a working `p4 info` → Perforce; `.git` with neither of those → git).

- **Perforce** → after every edit, run `p4 diff -du` on each touched file. If every line shows as changed, the Edit tool flattened CRLF to LF — resave the file with CRLF line endings before building or creating a changelist. See [references/common-mistakes.md](references/common-mistakes.md).
- **Avoiding the flattening on a CRLF or mixed file**: edit it with `python <skills-dir>/ue-core/scripts/replace_keep_eol.py <file> <old> <new>` instead of the Edit tool. Use `--old-file`/`--new-file` for multi-line text. It works on raw bytes, writes the line endings the matched text used, and, like Edit, fails unless `<old>` matches exactly once (`--all` replaces every match). To restore a file that was already flattened, resave it with CRLF line endings.
- **git or other** → skip this check; git repos don't generally hit the CRLF-flattening failure mode.

---

## FName GetOptions — Dynamic Dropdown Picker

```cpp
UFUNCTION(BlueprintCallable)
void Bar(UPARAM(meta = (GetOptions = BarParams)) FName Param);

UFUNCTION()
static TArray<FName> BarParams();  // returns the picker list; also works on UPROPERTY meta
```

Full reference: [references/FName.md](references/FName.md)

---

## GameplayTag Category Filter

```cpp
UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Config", meta=(Categories="GameplayEvent"))
FGameplayTag ExampleTag;

UFUNCTION(BlueprintCallable)
void Func(UPARAM(meta = (Categories="GameplayEvent")) FGameplayTag Tag);
```

Full reference: [references/GameplayTags.md](references/GameplayTags.md)

---

## Smart Pointers

| Pointer | When to Use |
|---------|------------|
| `TObjectPtr<T>` | UPROPERTY member UObject references (UE5 default) |
| `TWeakObjectPtr<T>` | Non-owning UObject refs; child class typed caches of parent-owned components |
| `TSoftObjectPtr<T>` | Asset instances loaded on demand |
| `TSoftClassPtr<T>` | Designer-assigned Blueprint classes (prefer over `TSubclassOf`) |
| `TSubclassOf<T>` | Hard class ref — only when justified, **always add a comment why** |
| `TSharedPtr<T>` | Non-UObject plain C++ types only |

**Soft pointer load site (hard rule):** a soft pointer stays null until something loads it — `Get()` never loads. Every `TSoftObjectPtr`/`TSoftClassPtr` member you declare or start reading needs an identified **load site** in the same change:
- **Default — async:** `UAssetManager::GetStreamableManager().RequestAsyncLoad(...)`; keep the returned `TSharedPtr<FStreamableHandle>` as a member while the asset is in use, and capture `this` as `TWeakObjectPtr` in the callback.
- **Exception — `LoadSynchronous()`:** allowed only with a one-line comment at the call naming why a hitch is acceptable (editor-only code, tiny asset, or already resident via a bundle/preload). Keep it out of `Tick` and other hot paths.
- **Null path:** code that resolves the pointer handles the not-yet-loaded case (`IsNull()` = unset, `IsPending()` = set but not loaded) — fail loud or defer, never dereference blindly.

Minimal async-load pattern (handle member, weak-`this` callback): [references/coding-standard.md](references/coding-standard.md) § "Async loading (TSoftClassPtr / TSoftObjectPtr)".

---

## Module & Include Lookup

**Step 1:** If `unreal-api` MCP is configured (see "Unreal Engine API Lookup" below), use `mcp__unreal-api__*` tools first:
- `mcp__unreal-api__search_unreal_api` — search by class/function name
- `mcp__unreal-api__get_include_path` — exact `#include` path for any class
- `mcp__unreal-api__get_class_reference` — full class member list with modules

**Step 2:** If MCP has no result, or isn't configured, fall back to `WebSearch` or an engine source grep to pin exact include paths.

Quick Build.cs rule:
```
Does my PUBLIC header use types from this module?
  YES → PublicDependencyModuleNames
  NO  → PrivateDependencyModuleNames
```

Editor-only modules (UnrealEd, AssetTools) go in `PrivateDependencyModuleNames` only in Editor-type targets.

---

## Common Mistakes

**Raw `UObject*` member without `UPROPERTY`** — GC invisible, pointer may dangle. Use `UPROPERTY() TObjectPtr<>`. See [references/common-mistakes.md](references/common-mistakes.md).

**`Instanced`/`EditInlineNew` subobject on a Blueprint CDO, child BP save fails with "Illegal reference to private object ... Unknown property"** — the subobject needs `RF_Public` (create it with `CreateDefaultSubobject` in the constructor, or pass `RF_Public` to `NewObject`).

**Modify TArray during ranged-for — undefined behavior:**
```cpp
for (const AActor* A : Actors) { Actors.Remove(A); }  // CRASH
for (int32 i = Actors.Num() - 1; i >= 0; --i)
{
    if (ShouldRemove(Actors[i]))
    {
        Actors.RemoveAt(i);
    }
}
```

**`TSharedPtr` on a `UObject`** — GC + refcount conflict, leaks or double-free. Use `UPROPERTY() TObjectPtr<>`.

**Missing `GetLifetimeReplicatedProps` when using `Replicated` specifier** — property silently never replicates. See [references/common-mistakes.md](references/common-mistakes.md).

**`AddDynamic` with a non-`UFUNCTION`** — compile error or crash at runtime.

**Soft pointer never loaded** — `Get()` on a `TSoftObjectPtr`/`TSoftClassPtr` with no load site returns null at runtime. Apply the "Soft pointer load site" rule under Smart Pointers. See [references/common-mistakes.md](references/common-mistakes.md).

**Pooled actor + deferred callback** — a `TWeakObjectPtr` captured in a timer/async-load callback can silently act on the wrong logical instance if the actor gets reused from a pool before the callback fires. Need a generation/visit-serial check. See [references/common-mistakes.md](references/common-mistakes.md).

**Forward-declared `USTRUCT` as a `UFUNCTION()` handler's parameter type** — compiles as a plain C++ declaration but UHT silently produces a broken/incomplete reflection entry (or fails outright) because it needs the struct's full layout, not just a pointer/reference-sized forward decl, to generate the parameter's reflection code. Trigger: adding a `UFUNCTION() void OnSomething(const FSomeStruct& arg);` handler for an *existing* `DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(..., const FSomeStruct&, ...)` you're binding via `AddDynamic`, in a header that only forward-declared `FSomeStruct`. Fix: `#include` the header defining `FSomeStruct` in full — check how any other existing listener of the same delegate declares its handler header; if it full-includes rather than forward-declares, that is the actual working pattern to copy, not the general "forward declare when only a pointer is needed" default. See [references/common-mistakes.md](references/common-mistakes.md).

**Edit tool flattens CRLF to LF** — on Perforce, can make an untouched file's lines all show as changed in `p4 diff -du`. See "Source Control — CRLF Resave Check" above and [references/common-mistakes.md](references/common-mistakes.md).

---

## Unreal Engine API Lookup (unreal-api MCP)

**Check availability first:** look for an `unreal-api` server in the agent's MCP config (e.g. `.mcp.json`).

- **Configured** → use the `unreal-api` MCP tools to verify UE C++ API usage instead of guessing. **Do not hallucinate signatures or #include paths.**
- **Not yet configured** → skip the verification step below with a warning that signatures/`#include` paths are unverified for this session; fall back to `WebSearch` or an engine source grep. Don't hard-block — this is a quality gate, not a build gate. See [codeturion/unreal-api-mcp](https://github.com/codeturion/unreal-api-mcp) for setup steps.

| When | Tool | Example |
|------|------|---------|
| Unsure about a function's parameters or return type | `get_function_signature` | `get_function_signature("AActor::GetActorLocation")` |
| Need the `#include` for a type | `get_include_path` | `get_include_path("ACharacter")` |
| Want to see all members on a class | `get_class_reference` | `get_class_reference("UCharacterMovementComponent")` |
| Searching for an API by keyword | `search_unreal_api` | `search_unreal_api("spawn actor")` |
| Checking if an API is deprecated | `get_deprecation_warnings` | `get_deprecation_warnings("K2_AttachRootComponentTo")` |
| Writing custom K2 nodes or editor tools | `get_class_reference` | `get_class_reference("UK2Node_SpawnActorFromClass")`, `get_class_reference("UEdGraphSchema_K2")` |

**Rules:**
- Before writing a UE API call you haven't used in this conversation, verify the signature with `get_function_signature`
- Before adding a `#include`, verify with `get_include_path` if unsure
- Covers: all Engine Runtime/Editor modules, built-in plugins (Enhanced Input, GAS, CommonUI, Niagara, etc.), Blueprint graph internals (UK2Node subclasses, EdGraphSchema, BlueprintGraph, KismetCompiler)
- Does NOT cover: third-party plugins or marketplace assets

Fall back to `WebSearch` if the MCP has no result, or engine source grep to pin exact include paths.
Note: `dev.epicgames.com` is behind Cloudflare and cannot be fetched directly — WebSearch returns cached excerpts instead.

---

## References — read when you need them

- [references/property-specifiers.md](references/property-specifiers.md) — UCLASS/UPROPERTY/UFUNCTION specifiers
- [references/delegate-patterns.md](references/delegate-patterns.md) — delegate types, binding and unbinding safely
- [references/container-patterns.md](references/container-patterns.md) — inline allocators, `TVariant`
- [references/ParallelFor.md](references/ParallelFor.md), [references/ScopeExit.md](references/ScopeExit.md), [references/Algo.md](references/Algo.md)
- [references/common-mistakes.md](references/common-mistakes.md) — every gotcha above, with symptom, trigger and fix

---

## Summary Checklist

**New class only:**
- [ ] Architecture Gate: type selection, depth test, module boundary, GAS/CMC — verdict issued (PASS/WARN/BLOCK)

**All .h / .cpp edits:**
- [ ] Names follow Epic's standard (or the project's existing convention)
- [ ] Comments only say why; none restates the code or justifies a workaround
- [ ] Braces on new lines for ALL blocks including single-statement and early-return guards — no braceless `if`
- [ ] Control-flow nesting stays below 7 levels deep — guard clause or extract a helper method instead of nesting further
- [ ] `UPROPERTY`/`UFUNCTION` on its own line; declaration on the next line
- [ ] Blank line between each `UPROPERTY`/`UFUNCTION` + declaration pair
- [ ] No alignment padding — single space before `=`, no extra spaces to align names
- [ ] Validation failures fail loud (`check`/`ensure`/`verify` per severity, or a logged `if`/return) — never a silent early-return
- [ ] Function params on one line; only break past 250 chars, finishing the param name first
- [ ] Smart pointers: `TSoftClassPtr` for designer Blueprint classes; `TWeakObjectPtr` for non-owned caches
- [ ] Every `TSoftObjectPtr`/`TSoftClassPtr` member has a load site in this change — `RequestAsyncLoad()` by default, or `LoadSynchronous()` with a one-line justification comment — and its resolver handles the not-yet-loaded case
- [ ] `TSharedPtr<FStreamableHandle>` member kept alive for async loads
- [ ] `BlueprintReadWrite` not on private members
- [ ] Forward declarations in headers; correct include order in .cpp
- [ ] `const` on non-modifying functions and parameters
- [ ] Run `python <skills-dir>/ue-core/scripts/check_code_style.py <file>` on every touched file — fix all FAIL findings before build
- [ ] Perforce projects only (see "Source Control — CRLF Resave Check"): after editing, `p4 diff -du` each touched file — if every line shows as changed, the Edit tool flattened CRLF to LF; resave with CRLF before build/CL
