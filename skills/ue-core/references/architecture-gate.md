# Architecture Gate — New Classes Only

Run this gate **only when creating a new class or header** — skip for edits to existing files. Work through all four checks; issue a PASS / WARN / BLOCK verdict before writing a line. A BLOCK means fix the design first. A WARN means state the issue and confirm with the user before proceeding.

## 1. Type Selection

Use the **ue-architecture** skill's 6-Question Decision Framework / Scope Decision Tree (Part 2) to pick the type — don't re-derive it here.

**WARN** — `AActor` with no transform, no tick, never placed in a level → prefer subsystem or `UObject`.

## 2. Depth Test

A **deep module** hides complex implementation behind a simple interface. A **shallow module** has an interface nearly as wide as its implementation — it moves complexity without hiding it.

**Deletion test**: *If I inlined this class at every call site, would the codebase be simpler?*
- **YES** → WARN: class is shallow — merge with an existing class or inline.
- **NO** → PASS.

## 3. Module Boundary

- Public header must reference only engine types + types from `PublicDependencyModuleNames`.
- **BLOCK** — public header importing types from a sibling gameplay module (circular coupling).
- **WARN** — class concept belongs in a different existing module.
- New class needs its own module only when it defines a seam other modules consume — otherwise add to the owning module.

## 4. GAS / CMC Constraints (when applicable)

- `UGameplayAbility` subclass: no raw `AActor*` members — use `FGameplayAbilityActorInfo`, handles, or `TWeakObjectPtr`.
- Damage / effects: route through `MakeOutgoingSpec` + `ApplyGameplayEffectSpecToTarget`, not `UGameplayStatics::ApplyDamage`.
- `UCharacterMovementComponent` subclass: no direct gameplay calls — emit delegates/events instead; pre-physics state in `UpdateCharacterStateBeforeMovement`.
- Ability tasks: `EndTask()` on every code path.
- Per-scale / per-mode config: data asset, not a `switch` on an enum.

**State your verdict before writing any code:**
```
VERDICT: PASS | WARN | BLOCK
BLOCK: [specific violation] → [what to do instead]
WARN:  [concern] → [suggested fix]
PASS:  [what checked out]
```
