# Test Components Reference

## Table of Contents
- [Overview](#overview)
- [SpawnHelper](#spawnhelper)
- [ActorTestSpawner](#actortestspawner)
- [MapTestSpawner](#maptestspawner)
- [PIENetworkComponent](#pienetworkcomponent)
- [InputTestActions](#inputtestactions)
- [CQTestSlateComponent](#cqtestslatecomponent)
- [CQTestAssetHelper](#cqtestassethelper)
- [FAssetBuilder](#fassetbuilder)

## Overview
The CQTest framework favors composition over inheritance — creating a new component is the recommended default way to extend it.

## SpawnHelper

### Purpose
Simplifies spawning Actors and other objects, providing a consistent spawn interface.

### Implementations
- ActorTestSpawner: creates a minimal UWorld for testing Actors and manages their destruction
- MapTestSpawner: creates a temporary map, or opens a specified level

### Example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST_CLASS(SpawnTest, "Game.Spawn")
{
    // SpawnHelper is used through a concrete implementation
    TEST_METHOD(SpawnActor_InValidWorld_Succeeds)
    {
        // See the ActorTestSpawner section
    }
};
```

## ActorTestSpawner

### Purpose
Creates a minimal UWorld for tests in an ActorTest context (no PIE loaded), and manages Actor spawning. Construction and destruction are RAII — there is no manual `InitializeWorld()`/`DestroyAllSpawnedActors()` call.

### Main methods
`FActorTestSpawner` inherits these from `FSpawnHelper` (`Components/SpawnHelper.h`):
```cpp
// Spawn an Actor at the origin — returns a reference, guaranteed non-null (asserts otherwise)
template<typename ActorType>
ActorType& SpawnActor(const FActorSpawnParameters& SpawnParameters = FActorSpawnParameters(), UClass* Class = nullptr);

// Spawn an Actor at a specific Location/Rotation — returns a reference, guaranteed non-null
template<typename ActorType>
ActorType& SpawnActorAt(const FVector& Location, const FRotator& Rotation, const FActorSpawnParameters& SpawnParameters = FActorSpawnParameters(), UClass* Class = nullptr);

// Create a plain UObject (not an AActor) tracked by the spawner
template<typename ObjectType>
ObjectType& SpawnObject();

// Get the test world
UWorld& GetWorld();
```

### Example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/ActorTestSpawner.h"

TEST_CLASS(ActorSpawnTest, "Game.Actor.Spawn")
{
    FActorTestSpawner Spawner;
    AMyCharacter* TestCharacter = nullptr;

    BEFORE_EACH()
    {
        TestCharacter = &Spawner.SpawnActor<AMyCharacter>();
    }

    TEST_METHOD(SpawnCharacter_AtOrigin_Success)
    {
        ASSERT_THAT(IsNotNull(TestCharacter));
        ASSERT_THAT(IsTrue(TestCharacter->IsValidLowLevel()));
    }

    TEST_METHOD(SpawnMultipleActors_AllValid)
    {
        AMyActor& Actor1 = Spawner.SpawnActorAt<AMyActor>(FVector(100, 0, 0), FRotator::ZeroRotator);
        AMyActor& Actor2 = Spawner.SpawnActorAt<AMyActor>(FVector(200, 0, 0), FRotator::ZeroRotator);

        ASSERT_THAT(IsTrue(Actor1.IsValidLowLevel()));
        ASSERT_THAT(IsTrue(Actor2.IsValidLowLevel()));
    }
};
```

### Notes
- No manual `InitializeWorld()`/`DestroyAllSpawnedActors()` call — the spawner's constructor/destructor manage the test World and every Actor it spawns
- `SpawnActor`/`SpawnActorAt` return references, not pointers, and are guaranteed non-null (they assert otherwise)
- Spawned Actors are automatically registered with the test world
- The test world is isolated from the game world and does not affect gameplay

## MapTestSpawner

### Purpose
Loads a named level (or a disposable temporary one) for testing within a particular level. Real type: `FMapTestSpawner` (`Components/MapTestSpawner.h`), a `struct` deriving `FSpawnHelper` — see [ActorTestSpawner](#actortestspawner) for the spawn methods it inherits (`SpawnActor`/`SpawnActorAt`/`SpawnObject`/`GetWorld`). Gated behind `WITH_AUTOMATION_TESTS`.

### Main methods
```cpp
// Construct against a named level — MapDirectory + MapName, not a single combined path
FMapTestSpawner(const FString& MapDirectory, const FString& MapName);

// Construct against a disposable temporary level instead of a named one
static TUniquePtr<FMapTestSpawner> CreateFromTempLevel(FTestCommandBuilder& InCommandBuilder);

// Queues the latent wait for the level load to finish — call outside a latent action,
// normally in BEFORE_EACH, right after construction
void AddWaitUntilLoadedCommand(FAutomationTestBase* TestRunner, TOptional<FTimespan> Timeout = CQTest::DefaultTimeout);

// Finds the first Pawn present in the loaded map (e.g. one spawned at a PlayerStart)
APawn* FindFirstPlayerPawn();
```

### Example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/MapTestSpawner.h"

TEST_CLASS(MapTest, "Game.Map")
{
    TUniquePtr<FMapTestSpawner> MapSpawner;

    BEFORE_EACH()
    {
        MapSpawner = MakeUnique<FMapTestSpawner>(TEXT("/Game/Maps"), TEXT("TestMap"));
        MapSpawner->AddWaitUntilLoadedCommand(TestRunner);
    }

    TEST_METHOD(SpawnActorInMap_Success)
    {
        // Assertions that touch the loaded world run after the queued load command, inside
        // a TestCommandBuilder step — not directly in BEFORE_EACH
        TestCommandBuilder
            .Then([this]() {
                AMyActor& Actor = MapSpawner->SpawnActor<AMyActor>();
                ASSERT_THAT(IsTrue(Actor.IsValidLowLevel()));
            });
    }
};
```

### Notes
- Level loading is asynchronous — `AddWaitUntilLoadedCommand` queues the wait; there's no synchronous "did it load" boolean to check
- Loading a large level can hurt test performance
- No manual unload call exists — the spawner's destructor tears the level down; own it via `TUniquePtr` (or let a plain member go out of scope)
- Epic's own boilerplate for this class uses a plain `TEST_CLASS`, not `TEST_CLASS_WITH_FLAGS` — nothing about `FMapTestSpawner` itself requires the `EditorContext` flag
- **Real-world idiom (confirmed against Epic's own Lyra source):** don't assume a Pawn exists the instant `AddWaitUntilLoadedCommand`'s wait resolves — chain a *second*, separate `TestCommandBuilder.StartWhen([this]() { return nullptr != MapSpawner->FindFirstPlayerPawn(); }, Timeout)` after it, and do the rest of setup (cast the pawn, grab its components) in the `.Do(...)`/`.Then(...)` that follows. "Map loaded" and "player pawn ready" are two separate waits in practice
- Resolve a level's package path with `CQTestAssetHelper::FindAssetPackagePathByName(LevelName)` rather than hardcoding it — but always check the returned `TOptional<FString>::IsSet()` before `.GetValue()`, since the asset may not exist

## PIENetworkComponent

### Purpose
Creates and connects a server and multiple client PIE (Play In Editor) instances for testing network replication and synchronization. Real type: `FPIENetworkComponent<NetworkDataType>` (`Components/PIENetworkComponent.h`), templated on a caller-defined state struct and built via a separate `FNetworkComponentBuilder<NetworkDataType>`. Gated behind `ENABLE_PIE_NETWORK_TEST` (`WITH_EDITOR && (WITH_DEV_AUTOMATION_TESTS || WITH_PERF_AUTOMATION_TESTS)`).

### Key features
- `FNetworkComponentBuilder` sets up the server and requested number of client PIE instances (`.WithClients(N)`), a game mode (`.WithGameMode(...)`), and packet-simulation settings (`.WithPacketSimulationSettings(...)`)
- The component itself is a fluent latent-command builder — `ThenServer`/`ThenClients`/`ThenClient`, `UntilServer`/`UntilClients`/`UntilClient`, `StartWhen`, `SpawnAndReplicate`, `ThenClientJoins`
- Each side (server, each client) has its own instance of the caller-supplied `NetworkDataType` state struct (deriving `FBasePIENetworkComponentState`), used to hold pointers to actors/values that side's callbacks need to reach

### Main methods
```cpp
// Construct — normally as a TEST_CLASS member-initializer using the class's own
// TestRunner/TestCommandBuilder/bInitializing (from TBaseTest)
FPIENetworkComponent(FAutomationTestBase* InTestRunner, FTestCommandBuilder& InCommandBuilder, bool IsInitializing);

// Run Action on a subsequent frame, on the server / on every client / on one client
FPIENetworkComponent& ThenServer(TFunction<void(NetworkDataType&)> Action);
FPIENetworkComponent& ThenClients(TFunction<void(NetworkDataType&)> Action);
FPIENetworkComponent& ThenClient(int32 ClientIndex, TFunction<void(NetworkDataType&)> Action);

// Poll Query every frame until it returns true or Timeout elapses
FPIENetworkComponent& UntilServer(TFunction<bool(NetworkDataType&)> Query, TOptional<FTimespan> Timeout = CQTest::DefaultTimeout);
FPIENetworkComponent& UntilClients(TFunction<bool(NetworkDataType&)> Query, TOptional<FTimespan> Timeout = CQTest::DefaultTimeout);
FPIENetworkComponent& UntilClient(int32 ClientIndex, TFunction<bool(NetworkDataType&)> Query, TOptional<FTimespan> Timeout = CQTest::DefaultTimeout);

// Spawn ActorToSpawn on the server and replicate it to every client, storing the resulting
// pointer at ResultStorage in each side's own state
template<typename ActorToSpawn, ActorToSpawn* NetworkDataType::*ResultStorage>
FPIENetworkComponent& SpawnAndReplicate(TOptional<FTimespan> Timeout = CQTest::DefaultTimeout);
```

`FNetworkComponentBuilder<NetworkDataType>`:
```cpp
FNetworkComponentBuilder& WithClients(int32 ClientCount);
FNetworkComponentBuilder& WithGameMode(TSubclassOf<AGameModeBase> InGameMode);
void Build(FPIENetworkComponent<NetworkDataType>& OutNetwork);
```

### Example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/PIENetworkComponent.h"

#include "GameFramework/GameModeBase.h"

#if ENABLE_PIE_NETWORK_TEST

struct FReplicationState : public FBasePIENetworkComponentState
{
    AMyNetworkActor* ReplicatedActor = nullptr;
};

// NETWORK_TEST_CLASS already applies EAutomationTestFlags::EditorContext | ProductFilter
NETWORK_TEST_CLASS(NetworkReplicationTest, "Game.Network")
{
    FPIENetworkComponent<FReplicationState> NetworkComponent{ TestRunner, TestCommandBuilder, bInitializing };

    BEFORE_EACH()
    {
        FNetworkComponentBuilder<FReplicationState>()
            .WithClients(1)
            .WithGameMode(AGameModeBase::StaticClass())
            .Build(NetworkComponent);
    }

    TEST_METHOD(ReplicatedVariable_ShouldSyncToClient)
    {
        const int32 TestValue = 100;

        NetworkComponent
            .SpawnAndReplicate<AMyNetworkActor, &FReplicationState::ReplicatedActor>(
                [TestValue](AMyNetworkActor& ServerActor) { ServerActor.SetReplicatedValue(TestValue); })
            .UntilClients([TestValue](FReplicationState& ClientState) {
                return ClientState.ReplicatedActor && ClientState.ReplicatedActor->GetReplicatedValue() == TestValue;
            })
            .ThenClients([this, TestValue](FReplicationState& ClientState) {
                ASSERT_THAT(AreEqual(TestValue, ClientState.ReplicatedActor->GetReplicatedValue()));
            });
    }
};

#endif // ENABLE_PIE_NETWORK_TEST
```

### Notes
- `NETWORK_TEST_CLASS(Name, "Dir")` already expands to `TEST_CLASS_WITH_FLAGS(Name, "Dir", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)` — don't add a second flags specifier
- Only available in an Editor context, and only when `ENABLE_PIE_NETWORK_TEST` is true (wrap the whole test file body in `#if ENABLE_PIE_NETWORK_TEST` / `#endif`)
- Network replication is asynchronous — use `UntilServer`/`UntilClients`/`UntilClient`, not a fixed delay
- No manual teardown call exists — the component's destructor restores pre-test PIE state
- **Needs `IrisCore` linked.** `SpawnAndReplicate`/`ReplicateToClients` call into Iris (`UReplicationSystem`/`UObjectReplicationBridge`) internally — a module that isn't in most projects' default dependency list (including the real production UE5.8 project this was verified against). Compiles without it; fails at link time (`LNK2019`) instead. Add `"IrisCore"` to your test module's `PrivateDependencyModuleNames` before writing a real network test — build-verified by temporarily adding it, confirming link success, then reverting, since that project doesn't otherwise use Iris networking

## InputTestActions

### Purpose
Injects InputActions into a Pawn, for testing the input system and input response. **Not** part of the core CQTest module — requires enabling the optional `CQTestEnhancedInput` plugin (`Engine/Plugins/Tests/CQTestEnhancedInput/CQTestEnhancedInput.uplugin`) in the `.uproject`'s `Plugins` array first. Its real public API is `FInputTestActions`/`FTestAction` from `Components/InputTestActions.h` — not a `Helpers/InputTestHelper.h` path.

### Main methods
`FTestAction` (subclass per input, one instance per action):
```cpp
class FTestAction
{
public:
    virtual void operator()(const APawn* Pawn);

    FString InputActionName;
    FInputActionValue InputActionValue;
};
```

`FInputTestActions` (subclass to expose the protected `PerformAction`):
```cpp
class FInputTestActions
{
public:
    explicit FInputTestActions(APawn* InPawn);

    // Stops any actively running actions and clears the action queue
    void StopAllActions();

    // Returns true if there are actions still queued
    bool HasActiveActions() const;

protected:
    // Queues Action to run this tick; re-runs every tick until Predicate returns true (or immediately if omitted)
    void PerformAction(TFunction<void(const APawn* Pawn)> Action, TFunction<bool()> Predicate = nullptr);
};
```

### Example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/ActorTestSpawner.h"
#include "Components/InputTestActions.h"

struct FJumpInputAction : public FTestAction
{
    FJumpInputAction()
    {
        InputActionName = TEXT("Jump");
        InputActionValue = true;
    }
};

// FInputTestActions::PerformAction is protected — subclass it to expose the actions your test needs
class FMyCharacterInputActions : public FInputTestActions
{
public:
    explicit FMyCharacterInputActions(APawn* Pawn) : FInputTestActions(Pawn) {}

    void Jump() { PerformAction(FJumpInputAction{}); }
};

TEST_CLASS(InputTest, "Game.Input")
{
    FActorTestSpawner Spawner;
    AMyCharacter* TestCharacter = nullptr;
    TUniquePtr<FMyCharacterInputActions> InputActions;
    float InitialZ = 0.f;

    BEFORE_EACH()
    {
        TestCharacter = &Spawner.SpawnActor<AMyCharacter>();
        TestCharacter->AutoPossessPlayer = EAutoReceiveInput::Player0;
        InputActions = MakeUnique<FMyCharacterInputActions>(TestCharacter);
        InitialZ = TestCharacter->GetActorLocation().Z;
    }

    TEST_METHOD(JumpAction_ShouldTriggerJump)
    {
        InputActions->Jump();

        // Wait for the jump to happen
        AddCommand(new FWaitUntil(*TestRunner, [&]() {
            return TestCharacter->GetActorLocation().Z > InitialZ;
        }));

        ASSERT_THAT(IsTrue(TestCharacter->IsJumping()));
    }
};
```

### Notes
- The target Pawn must already have its input mapping configured
- Input action names must match the project's Enhanced Input mapping context
- Physics simulation takes time — use `FWaitUntil` to wait for the result
- `PerformAction`'s `Predicate` argument (omitted above) lets an action repeat every tick until a condition is met — useful for sustained input like held movement

## CQTestSlateComponent

### Purpose
Waits for the **Slate application's own tick loop** to run a given number of times. Real type: `FCQTestSlateComponent` (`Components/CQTestSlateComponent.h`) — a tick counter, not a callback registry. Slate/UMG widget updates propagate on Slate ticks, which don't happen synchronously with a direct `TickComponent()` call or even the game world's actor tick — this component is for waiting out that propagation, not a general-purpose "advance N ticks" utility for arbitrary actors/components. Testing an ordinary (non-Slate) component's tick logic doesn't need this: call `TickComponent(DeltaTime, ...)` directly on the component under test and assert immediately.

### Main methods
```cpp
// Constructs and starts counting Slate ticks from this point
FCQTestSlateComponent();

// Returns true once Ticks Slate ticks have elapsed since construction — meant to be the sole
// statement in a latent predicate (StartWhen/Until/FWaitUntil), not called standalone
bool HaveTicksElapsed(uint32 Ticks);

// Total Slate ticks elapsed since construction
uint32 GetTotalElapsedTicks();
```

### Example
Epic's own worked example (`FCQTestSlateComponent`'s API doc page):
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/CQTestSlateComponent.h"

TEST_CLASS(MyFixtureName, "Slate.Example")
{
    TUniquePtr<FCQTestSlateComponent> SlateComponent;

    BEFORE_EACH()
    {
        SlateComponent = MakeUnique<FCQTestSlateComponent>();
    }

    TEST_METHOD(HaveTicksElapsed_WaitUntil_EventuallyReturnsTrue)
    {
        TestCommandBuilder
            .StartWhen([this]() { return SlateComponent->HaveTicksElapsed(3); })
            .Then([this]() { ASSERT_THAT(IsTrue(SlateComponent->GetTotalElapsedTicks() >= 3)); });
    }
};
```

### Notes
- Not a callback/notification system — there is no `RegisterOnUIUpdated`/`NotifyUIUpdated`-style API on the real class
- Use it specifically when the thing under test is Slate/UMG-driven and needs the Slate tick loop to run some number of times before an assertion is valid (e.g. a UMG-bound value propagating to a widget) — not for testing an ordinary actor/component's own `Tick`/`TickComponent`, which can be called and asserted on directly without any latent wait
- `HaveTicksElapsed` is meant to be used as the sole statement inside a latent predicate (`StartWhen`/`Until`/`FWaitUntil`) — it has internal state (`ExpectedTick`) that's set up for exactly that repeated-poll usage pattern

## CQTestAssetHelper

### Purpose
A namespace (not a class) of free functions for searching and filtering assets in the AssetRegistry. Real location: `Helpers/CQTestAssetHelper.h`. Every function comes in a name-only overload and a `FARFilter`-scoped overload (built via [FAssetBuilder](#fassetbuilder)).

### Main methods
```cpp
namespace CQTestAssetHelper
{
    // Package path of an asset by name (unspecified which match if the name isn't unique)
    TOptional<FString> FindAssetPackagePathByName(const FString& Name);
    TOptional<FString> FindAssetPackagePathByName(const FARFilter& Filter, const FString& Name);

    // All assets matching an AssetRegistry filter
    TArray<FAssetData> FindAssetsByFilter(const FARFilter& Filter);

    // A Blueprint's UClass by name, or all Blueprint UClasses matching a filter
    UClass* GetBlueprintClass(const FString& Name);
    UClass* GetBlueprintClass(const FARFilter& Filter, const FString& Name);

    // A Data Blueprint's UObject by name, or all Data Blueprint UObjects matching a filter
    UObject* FindDataBlueprint(const FString& Name);
    UObject* FindDataBlueprint(const FARFilter& Filter, const FString& Name);

    // Declared here but NOT implemented in UE 5.8's CQTestAssetHelper.cpp - calling either
    // compiles but fails to link (LNK2019). Don't use; there's no multi-result equivalent for
    // Blueprint/Data-Blueprint search specifically - fall back to FindAssetsByFilter above and
    // filter/cast the results yourself.
    TArray<UClass*> GetBlueprintClasses(const FARFilter& Filter);
    TArray<UObject*> FindDataBlueprints(const FARFilter& Filter);
}
```

### Example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Helpers/CQTestAssetHelper.h"
#include "Helpers/CQTestAssetFilterBuilder.h"

TEST_CLASS_WITH_FLAGS(AssetTest, "Game.Asset", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
{
    TEST_METHOD(FindBlueprint_ByName_ShouldSucceed)
    {
        UClass* BlueprintClass = CQTestAssetHelper::GetBlueprintClass(TEXT("BP_TestCharacter"));

        ASSERT_THAT(IsNotNull(BlueprintClass));
    }

    TEST_METHOD(FindAssets_InGamePath_ShouldFindAssets)
    {
        FARFilter Filter = CQTestAssetHelper::FAssetFilterBuilder()
            .WithPackagePath(TEXT("/Game"))
            .IncludeRecursivePaths()
            .Build();

        TArray<FAssetData> FoundAssets = CQTestAssetHelper::FindAssetsByFilter(Filter);

        ASSERT_THAT(IsTrue(FoundAssets.Num() > 0));
    }
};
```

### Notes
- Only available in an Editor context — restrict the `TEST_CLASS` via `TEST_CLASS_WITH_FLAGS(..., EAutomationTestFlags::EditorContext | ...)`
- If a `TEST_CLASS` calls these from its own constructor (rather than `BEFORE_EACH`/a `TEST_METHOD`), guard on `bInitializing == false` first — plugin-contributed assets may not be registered yet during initialization
- Blueprint asset loading is slow — prefer Latent Actions
- Search results may contain multiple assets, so validate them
- `GetBlueprintClasses`/`FindDataBlueprints` link-fail in UE 5.8 (see Main methods above) — build-verified against a real production project's Editor target, DebugGame Win64
- Epic's own docs mark `CQTestBlueprintHelper` — an older, separate header — deprecated in favor of `CQTestAssetHelper`; if you see the older name anywhere, it's the same job, superseded
- Designed to pair with [MapTestSpawner](#maptestspawner), not as a standalone lookup utility — confirmed by real Lyra usage: resolve a Blueprint with `GetBlueprintClass`/`FindAssetPackagePathByName`, then spawn it into the spawner's world

## FAssetBuilder

### Purpose
Builds an `FARFilter` for the `CQTestAssetHelper` functions above. Real type: `CQTestAssetHelper::FAssetFilterBuilder` (`Helpers/CQTestAssetFilterBuilder.h`) — a `class`, member-chained, terminated by `.Build()`; it does not expose its filter state as public fields.

### Main methods
```cpp
namespace CQTestAssetHelper
{
    class FAssetFilterBuilder
    {
    public:
        FAssetFilterBuilder& WithPackageName(const FName& PackageName);
        FAssetFilterBuilder& WithPackagePath(const FName& PackagePath);
        FAssetFilterBuilder& WithSoftObjectPath(const FSoftObjectPath& SoftObjectPath);
        FAssetFilterBuilder& WithClassPath(const FTopLevelAssetPath& ClassPath);
        FAssetFilterBuilder& WithTagAndValue(const FName& Tag, TOptional<FString> Value);
        FAssetFilterBuilder& IncludeRecursivePaths();
        FAssetFilterBuilder& IncludeRecursiveClasses();
        FAssetFilterBuilder& IncludeOnlyOnDiskAssets();

        // Builds the FARFilter from everything specified above
        FARFilter Build();
    };
}
```

### Example
```cpp
TEST_METHOD(AssetFilter_CustomSearch_ShouldSucceed)
{
    FARFilter Filter = CQTestAssetHelper::FAssetFilterBuilder()
        .WithPackagePath(TEXT("/Game/Blueprints"))
        .WithClassPath(FTopLevelAssetPath(TEXT("/Script/Engine"), TEXT("Blueprint")))
        .IncludeRecursivePaths()
        .Build();

    TArray<FAssetData> Assets = CQTestAssetHelper::FindAssetsByFilter(Filter);

    ASSERT_THAT(IsTrue(Assets.Num() > 0));
}
```

### Notes
- Every `With*` method can be called multiple times to add further matches, not just once
- Sub-paths and subclasses are excluded by default — call `IncludeRecursivePaths()`/`IncludeRecursiveClasses()` to include them
- `Build()` produces a plain `FARFilter` — pass it to `CQTestAssetHelper`'s filter-taking overloads, don't hold onto the builder itself
