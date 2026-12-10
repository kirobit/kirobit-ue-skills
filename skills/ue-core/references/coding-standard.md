# UE C++ Coding Standard

Full coding rules — see `ue-core/SKILL.md` for the summary checklist.

## 1. Naming Conventions

### Variables, members and parameters
- `PascalCase` everywhere (Epic's standard): `Health`, `HitLocation`, `DamageAmount`
- Booleans: `b` prefix: `bIsEnabled`, `bShouldDestroy`
- In a project with its own convention, match the surrounding code instead

### Functions: `PascalCase` — `GetHealth()`, `CalculateDamage()`

### Constants
```cpp
namespace GameConstants
{
    const float MaxHealth = 100.0f;
    const int32 MaxPlayers = 64;
}
```

### Macros: `SCREAMING_SNAKE_CASE` — `MAX_INVENTORY_SIZE`

### Enums
```cpp
enum class EWeaponType : uint8 { Rifle, Pistol, Shotgun };
```

---

## 2. Code Structure

### Early Returns (guard clauses)
```cpp
// BAD: deeply nested
void ProcessData(UObject* object) { if (object) { if (object->IsValid()) { ... } } }

// GOOD: early returns
void ProcessData(UObject* Object)
{
    if (!Object)
    {
        return;
    }
    if (!Object->IsValid())
    {
        return;
    }
    // Process
}
```

### Braces on new line (Allman — always, even single-statement blocks)
```cpp
// BAD
int32 GetSize() const { return Size; }

// GOOD
int32 GetSize() const
{
    return Size;
}
```

### Header organization: functions first (public/protected/private), then variables

### Function parameters on single line when possible
```cpp
// GOOD
bool bHit = world->SweepMultiByChannel(hitResults, traceStart, traceEnd, FQuat::Identity, TraceChannel, sphereShape, queryParams);
```

---

## 3. Smart Pointers

| Pointer | Use |
|---------|-----|
| `TObjectPtr<T>` | UPROPERTY member UObject references (UE5 default) |
| `TWeakObjectPtr<T>` | Non-owning refs; child-class typed caches of parent-owned components |
| `TSoftObjectPtr<T>` | Asset instances loaded on demand |
| `TSoftClassPtr<T>` | Designer-assigned Blueprint classes — **prefer over TSubclassOf** |
| `TSubclassOf<T>` | Hard ref — only when justified; **always add a comment explaining why** |
| `TSharedPtr<T>` | Non-UObject plain C++ types only |

### TSoftClassPtr Decision Guide

| Situation | Use |
|---|---|
| Designer picks Blueprint in editor | `TSoftClassPtr` |
| Class only needed when a system activates | `TSoftClassPtr` |
| Class needed at startup before streaming | `TSubclassOf` *(comment required)* |
| Class set directly in C++ (not editor-exposed) | `TSubclassOf` *(comment required)* |

### Pointer Validation
```cpp
void ProcessActor(AActor* actor)
{
    if (!ensure(actor))
    {
        UE_LOG(LogTemp, Error, TEXT("ProcessActor called with null actor!"));
        return;
    }
    actor->Destroy();
}

void UpdateTarget()
{
    if (!TargetActor.IsValid())
    {
        return;
    }
    AActor* target = TargetActor.Get();
}
```

---

## 4. Async & Threading Safety

### Async tasks — always TWeakObjectPtr
```cpp
void AMyActor::StartBackgroundWork()
{
    TWeakObjectPtr<AMyActor> WeakThis(this);
    AsyncTask(ENamedThreads::AnyBackgroundThreadNormalTask, [WeakThis]()
    {
        AsyncTask(ENamedThreads::GameThread, [WeakThis]()
        {
            if (!WeakThis.IsValid())
            {
                return;
            }
            WeakThis->OnWorkComplete();
        });
    });
}
```

### Async loading (TSoftClassPtr / TSoftObjectPtr)
```cpp
// Header
UPROPERTY(EditDefaultsOnly, Category="Spawning")
TSoftClassPtr<AMyBaseActor> ActorClass;
TSharedPtr<FStreamableHandle> LoadHandle; // keep alive while the loaded asset is in use

// Source
void AMySystem::RequestSpawn(const FVector& SpawnLocation)
{
    if (ActorClass.IsNull())
    {
        return;
    }

    TWeakObjectPtr<AMySystem> WeakThis(this);
    FVector CachedLocation = SpawnLocation;

    LoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        ActorClass.ToSoftObjectPath(),
        [WeakThis, CachedLocation]()
        {
            if (!WeakThis.IsValid())
            {
                return;
            }
            WeakThis->OnClassLoaded(CachedLocation);
        }
    );
}
```

Every soft pointer member needs a load site like this one — see SKILL.md's "Soft pointer load site" rule. `LoadSynchronous()` is the justified exception (one-line comment at the call: editor-only, tiny asset, or already resident) and stays out of `Tick`/hot paths.

---

## 5. Include Order

```cpp
// .cpp file:
#include "MyActor.h"         // 1. Current class header

#include "Components/StaticMeshComponent.h"  // 2. Engine headers (alphabetical)
#include "Engine/World.h"

#include "MyProject/Systems/BuildingSystem.h" // 3. Project headers (alphabetical)

#include "ThirdParty/SomeLibrary.h"           // 4. Third-party headers
```

Forward declarations in headers when only pointer/reference is needed.

---

## 6. UPROPERTY / UFUNCTION Specifiers

### UPROPERTY order: Edit → Blueprint → Category → Meta
```cpp
UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stats", meta = (ClampMin = "0.0", ClampMax = "100.0"))
float DefaultSpeed;
```

### UFUNCTION order: Blueprint → Category → Net
```cpp
UFUNCTION(BlueprintCallable, Category = "Stamina")
bool ConsumeStamina(float amount);
```

### Private member access rule
`BlueprintReadWrite` is NOT allowed on private members (UHT compile error).

```cpp
// BAD
private:
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Stats")
    float MaxCarryWeight;

// GOOD — AllowPrivateAccess
private:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Stats", meta=(AllowPrivateAccess="true"))
    float MaxCarryWeight;

// GOOD — public getter
public:
    UFUNCTION(BlueprintPure, Category="Stats")
    float GetMaxCarryWeight() const;
private:
    UPROPERTY(EditAnywhere, Category="Stats")
    float MaxCarryWeight;
```

---

## 7. Const Correctness

```cpp
float GetHealth() const { return Health; }              // const on non-modifying functions
void ProcessData(const FVector& location, const AActor* actor) { } // const params
```

---

## 8. Logging

```cpp
// Error: critical failures; Warning: recoverable issues; Log: general info
UE_LOG(LogTemp, Error, TEXT("Critical: %s is null"), *GetName());
UE_LOG(LogTemp, Warning, TEXT("Health depleted for %s"), *GetName());
UE_LOG(LogTemp, Log, TEXT("System initialized successfully"));
```

---

## 9. Magic Numbers — Use Named Constants

```cpp
// BAD
if (damage > 50.0f) ApplyEffect(2.5f);

// GOOD
namespace CombatConstants
{
    const float CriticalDamageThreshold = 50.0f;
    const float CriticalDamageMultiplier = 2.5f;
}
if (damage > CombatConstants::CriticalDamageThreshold)
{
    ApplyEffect(CombatConstants::CriticalDamageMultiplier);
}
```

---

## Summary Checklist

**Naming**
- [ ] Variables, members and parameters: `PascalCase` (booleans: `bPascalCase`)
- [ ] Functions: `PascalCase`; Enums: `EEnumName` with `PascalCase` values
- [ ] Test files: `<Feature>Tests.cpp` in `Source/<Module>/Tests/`

**Code Style**
- [ ] Braces on new lines (Allman style)
- [ ] Single-statement blocks include braces
- [ ] Function/delegate parameters on single line when possible
- [ ] Early returns and guard clauses reduce nesting — control-flow nesting stays below 7 levels deep (enforced FAIL by `check_code_style.py`)

**Memory & Safety**
- [ ] `TSoftClassPtr` for designer-assigned Blueprint classes
- [ ] `TSubclassOf` only when justified — comment explains why
- [ ] Every soft pointer member has a load site (`RequestAsyncLoad()`, or justified `LoadSynchronous()`) and a not-yet-loaded path
- [ ] `TSharedPtr<FStreamableHandle>` member kept alive for async loads
- [ ] Pointers validated with `ensure()` for unexpected nulls
- [ ] Async callbacks capture `this` as `TWeakObjectPtr` and validate before use

**Headers & Includes**
- [ ] Header: functions first (public/protected/private), then variables
- [ ] Includes ordered: current header, engine, project, third-party
- [ ] Forward declarations in headers

**Quality**
- [ ] `const` on non-modifying functions and parameters
- [ ] UPROPERTY specifiers: Edit → Blueprint → Category → Meta
- [ ] UFUNCTION specifiers: Blueprint → Category → Net
- [ ] `BlueprintReadWrite` not on private members
- [ ] Magic numbers replaced with named constants
