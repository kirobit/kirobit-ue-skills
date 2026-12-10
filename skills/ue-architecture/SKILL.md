---
name: ue-architecture
description: MANDATORY automatic usage before designing any new UE5 class, system, or feature. Covers both design principles (what to build — SOLID, GAS vs Component, composition-over-inheritance) and UE system architecture (where it lives — subsystem scope, data flow, module boundaries, framework class selection). Read BEFORE any architectural decision, choosing between components vs. inheritance vs. GAS, deciding subsystem ownership, or evaluating actor vs. component vs. subsystem placement.
---

# UE Architecture

Two-part skill: **Part 1** answers "what should we build and how?", **Part 2** answers "where does it live in UE, who owns the data, and how does it flow?"

## ⚠️ MANDATORY AUTOMATIC USAGE

Apply immediately and automatically when:
- ✅ Before designing any new class, component, or subsystem
- ✅ Before choosing between components vs. inheritance vs. GAS
- ✅ Before deciding where a system lives (subsystem? component? actor?)
- ✅ Before designing data flow between systems
- ✅ When auditing existing architecture

**Correct behavior:**
```
User: "Add an inventory system"
Agent: [reads ue-architecture SKILL.md]  ← Do this FIRST
Agent: "Inventory is per-entity state → UActorComponent.
         Item definitions are static config → UDataAsset.
         Global crafting recipes → UWorldSubsystem reads DataAssets."
Agent: [writes code]
```

---

## Part 1: Design Principles

### Core Principles

- **DRY** — Extract repeated code into reusable components/interfaces. If two actors have the same damage logic, it belongs in `UHealthComponent`.
- **KISS** — Prefer readable solutions. If a function needs a long comment to explain, simplify it.
- **YAGNI** — Implement only what's required now. Delete unused code rather than commenting it out.

### Single Responsibility Principle
Each class/component should have one reason to change. Use components to separate concerns:

```cpp
// BAD: Actor does everything
class ACharacter { Health, Movement, Inventory, Combat, AI... }

// GOOD: Separate components
class UHealthComponent    { /* health only */ }
class UInventoryComponent { /* inventory only */ }
class UCombatComponent    { /* combat only */ }
```

### Loose Coupling via Interfaces
```cpp
// BAD: Tight coupling
HealthComponent->OnDeath.AddDynamic(InventoryComponent, &Drop);

// GOOD: Interface-based
if (actor->Implements<UDamageableInterface>())
{
    IDamageableInterface::Execute_ApplyDamage(actor, damage);
}
```

### GAS vs. Component vs. Subsystem Decision Matrix

| Scenario | Recommended |
|---|---|
| Networked abilities with prediction | GAS |
| Stacking buffs/debuffs with modifiers | GAS (`GameplayEffect`) |
| Runtime ability grant/revoke | GAS |
| Self-contained, reusable mechanic | `UActorComponent` |
| Simple stat (health, stamina) — SP | `UActorComponent` |
| Global game service (quests, audio) | `USubsystem` |
| Per-player service | `ULocalPlayerSubsystem` |
| Cross-system interface contract | `UInterface` |

> **GAS rule of thumb:** If you're thinking "it would be *nice* to have GAS here", you probably don't need it. GAS pays off for networked, tag-gated, attribute-modifying ability systems — not single-player one-off mechanics.

### Design Stress Test (run before writing code on any non-trivial system)

| Question | What it catches |
|---|---|
| **Deletion Test** — if I remove this system entirely, what breaks? | Over-engineering |
| **Growth DNA** — can this handle 10× load without restructuring? | Premature lock-in |
| **Phase Gate** — what must exist before I can build this? | Dependency misorder |
| **Failure Isolation** — when this fails, does it cascade? | Missing circuit breakers |

> One-line gut-check: *"Delete it. Scale it 10×. Order it correctly. Break it safely."*

### Quick Checklist

- [ ] Am I duplicating existing code? (DRY)
- [ ] Is this the simplest solution? (KISS)
- [ ] Do I actually need this now? (YAGNI)
- [ ] Does this class have one clear purpose? (SRP)
- [ ] Am I depending on interfaces, not implementations? (DIP)
- [ ] Should this be a Component instead of in the Actor?

---

## Part 2: UE System Architecture

### The Six Types

| Type | Lifetime | Count | Owns |
|------|----------|-------|------|
| **GameInstanceSubsystem** | Process (survives level transitions) | One per game | Global state, cross-level persistence |
| **WorldSubsystem** | World (destroyed on level change) | One per world | Level-scoped simulation, world state |
| **PlayerController** | Session (one per connected player) | One per player | Input mode, camera, UI orchestration |
| **Pawn** | Actor (spawned/destroyed freely) | Many | Physical presence, movement, interaction |
| **ActorComponent** | Owner actor | Many per actor | Modular capability attached to any actor |
| **DataAsset** | Persistent (loaded from content) | As authored | Configuration, recipes, tuning — pure data |

### 6-Question Decision Framework

Answer in order:

1. **Is it data or behavior?** → Pure data (numbers, recipes, tuning) = **DataAsset**
2. **Does it need a physical presence?** → Yes, at a location = **Pawn/AActor**; capability bolted onto something = **ActorComponent**
3. **Does it survive level transitions?** → Yes = **GameInstanceSubsystem**
4. **Is it scoped to the current world?** → Yes = **WorldSubsystem**
5. **Is it per-player orchestration?** → Yes = **PlayerController**
6. **Is it a reusable capability?** → Multiple actor types need it = **ActorComponent**

### Scope Decision Tree

```
Persists across level transitions?
├── YES → UGameInstanceSubsystem (save system, global ledger)
└── NO → World-wide shared state?
    ├── YES → UWorldSubsystem (power grid, AI director, wave spawner)
    └── NO → Belongs to a single entity?
        ├── YES → UActorComponent (health, inventory, stamina)
        └── NO → Configuration/recipe data?
            ├── YES → UDataAsset
            └── NO → Re-examine — one of the above should fit
```

### 7 Architecture Heuristics

| # | Heuristic | Question |
|---|-----------|----------|
| 1 | **Single Owner** | Does exactly one subsystem own the authoritative state? |
| 2 | **Scope Match** | Does subsystem scope match data lifetime? |
| 3 | **Dependency Direction** | Do dependencies point toward core? No cycles. |
| 4 | **Interface First** | Is the contract defined via interfaces before implementation? |
| 5 | **Command, Don't Call** | Does inter-subsystem communication use event structs, not direct calls? |
| 6 | **Tick Budget** | Fixed-rate ticks for simulation state; per-frame ticks for presentation only. |
| 7 | **Replication Ready** | Could a server own this state and replicate it without restructuring? |

### Common Patterns

**Subsystem + DataAsset** (most well-architected UE systems):
```
UCraftingSubsystem (WorldSubsystem)     reads  CraftingRecipeData[] (DataAssets)
UQuestSubsystem (GameInstanceSubsystem) reads  QuestDefinition[]   (DataAssets)
```

**Actor + Component Composition:**
```
APlayerCharacter
  ├── UHealthComponent
  ├── UStaminaComponent
  ├── UInventoryComponent
  └── UCombatComponent
```

### General Safety

- [ ] No raw `AActor*` pointers stored across frames without a validity check
- [ ] No `UObject` created outside the Game Thread without explicit thread safety
- [ ] `IsValid()` checks before any deferred/async access to `UObject`s

### Anti-Patterns

| Anti-Pattern | Fix |
|---|---|
| God Subsystem | Split by domain |
| Stateful DataAsset | Use struct/subsystem for runtime state |
| Controller Overload | Simulation belongs in WorldSubsystem |
| Inheritance over Composition | Use ActorComponents |
| Dual Ownership | Exactly one subsystem owns each state |
| Direct Cross-Module Coupling | Define interfaces in core module |

### Module Boundary Rules

1. **Core module** — types, enums, structs, interfaces, framework classes. No gameplay logic.
2. **Domain modules** — subsystems, actors, components for one domain. Public API = `Public/` headers.
3. **Dependency direction is always toward core.** Never downstream.
4. **Interface headers live in core.** If module A and B communicate, the interface is in core's `Interfaces/`.

### State Your Verdict

Before writing any code, run through the General Safety checklist above plus whichever other Part 2 sections apply, and state:

```
VERDICT: PASS | WARN | BLOCK
BLOCK: [specific violation] → [what to do instead]
WARN:  [concern] → [suggested fix]
PASS:  [what checked out]
```

### Output Template (use when mapping a new system)

```markdown
## UE System Map: [Concept Name]

### Proposed Architecture
| Element | UE Type | Rationale |

### Data vs. Behavior Split
- DataAssets: [authored configuration]
- Runtime State: [what changes at runtime, and who owns it]

### Data Ownership
| Data | Owner | Scope | Justification |

### Data Flow
[Source] → [Transform] → [Consumer]

### Decision Log
- Considered [alternative] for [element], chose [selected] because [reason]
```

---

## References

- **Data flow diagram templates** → [references/Data_Flows_Template.md](references/Data_Flows_Template.md)

## Skill Chain

| Skill | Question answered |
|---|---|
| **ue-architecture** (this) | What to build? Where does it live? |
| **ue-core** | Which module goes in Build.cs? How do I write the C++ correctly (naming, specifiers, FName/GameplayTags patterns)? |
| **ue-ci** | Build automatically (chains into ue-test) |
| **ue-test** | Write or run CQTest automation tests |
