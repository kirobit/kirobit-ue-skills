# Test Types In Detail

## Table of Contents
- [Overview](#overview)
- [Basic Tests](#basic-tests)
- [Structured Tests (TEST_CLASS)](#structured-tests-test_class)
- [Actor Testing](#actor-testing)
- [Animation Testing](#animation-testing)
- [Input Testing](#input-testing)
- [Network Testing](#network-testing)
- [Map Testing](#map-testing)

## Overview
CQTest supports several kinds of tests, from simple logic checks to complex integration tests of game systems. Picking the right test type improves both test efficiency and maintainability.

CQTest has no built-in parametric/data-driven test support — each case needs its own `TEST_METHOD`, unlike e.g. GoogleTest's `TEST_P`. It's not the right fit for sweeping many assets or fuzzing many inputs through one test body; write a loop inside a single `TEST_METHOD` instead if that's the shape you need, accepting that a failure partway through won't isolate which input failed the way separate methods would.

## Basic Tests

### When to use
- Simple logic/assertion checks
- Standalone functional tests
- Tests that don't need Setup/Teardown
- One-shot verifications

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST(MathUtilsTest, "Game.Math")
{
    // Test a math utility function
    const float Result = FMath::Max(10.0f, 20.0f);
    ASSERT_THAT(AreEqual(20.0f, Result));
}

TEST(StringManipulationTest, "Game.String")
{
    // Test string handling
    FString TestString = TEXT("Hello World");
    TestString = TestString.ToUpper();

    ASSERT_THAT(AreEqual(TEXT("HELLO WORLD"), TestString));
}

TEST(InventoryValidationTest, "Game.Inventory")
{
    // Validate inventory logic (no Actor needed)
    const int32 MaxCapacity = 100;
    const int32 CurrentLoad = 50;
    const bool CanAddItem = (CurrentLoad < MaxCapacity);

    ASSERT_THAT(IsTrue(CanAddItem));
}
```

### Best practices
- Keep tests small and focused
- Verify exactly one piece of logic per test
- Use clear test names that describe the expected behavior
- Avoid complex setup in basic tests

## Structured Tests (TEST_CLASS)

### When to use
- Tests that need Setup/Teardown
- Multiple tests sharing the same setup
- Tests that need to maintain state across test methods
- Groups of tests for a related feature area

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST_CLASS(PlayerHealthTest, "Game.Character.Health")
{
    APlayerCharacter* TestPlayer = nullptr;
    float InitialHealth = 100.0f;

    BEFORE_EACH()
    {
        // Runs before every test
        TestPlayer = NewObject<APlayerCharacter>();
        TestPlayer->SetHealth(InitialHealth);
    }

    AFTER_EACH()
    {
        // Runs after every test
        if (TestPlayer)
        {
            TestPlayer->MarkAsGarbage();
        }
    }

    TEST_METHOD(Damage_ShouldReduceHealth)
    {
        const float DamageAmount = 20.0f;
        TestPlayer->TakeDamage(DamageAmount, FDamageEvent(), nullptr, nullptr);

        ASSERT_THAT(AreEqual(80.0f, TestPlayer->GetHealth()));
    }

    TEST_METHOD(Heal_ShouldNotExceedMaxHealth)
    {
        TestPlayer->TakeDamage(50.0f, FDamageEvent(), nullptr, nullptr);
        TestPlayer->Heal(100.0f);

        ASSERT_THAT(AreEqual(100.0f, TestPlayer->GetHealth()));
    }

    TEST_METHOD(Death_ShouldTriggerEvent)
    {
        bool DeathEventTriggered = false;
        TestPlayer->OnDeath.AddLambda([&]() { DeathEventTriggered = true; });

        TestPlayer->TakeDamage(150.0f, FDamageEvent(), nullptr, nullptr);

        ASSERT_THAT(IsTrue(DeathEventTriggered));
    }
};
```

### Best practices
- Use BEFORE_EACH/AFTER_EACH to keep tests independent
- Group related tests in the same TEST_CLASS
- Avoid sharing mutable state between tests
- Use protected helper methods to cut down on duplication

## Actor Testing

### When to use
- Testing an Actor's lifecycle and behavior
- Verifying interactions between Actors
- Testing components and subobjects
- Simulating Actors from a gameplay scenario

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/ActorTestSpawner.h"

TEST_CLASS(WeaponSystemTest, "Game.Weapon")
{
    FActorTestSpawner Spawner;
    AWeaponActor* TestWeapon = nullptr;
    ACharacter* TestCharacter = nullptr;

    BEFORE_EACH()
    {
        // FActorTestSpawner's constructor/destructor automatically manage the test
        // World and every Actor it spawns — no manual Initialize/Destroy calls needed
        TestCharacter = &Spawner.SpawnActor<ACharacter>();
        TestWeapon = &Spawner.SpawnActorAt<AWeaponActor>(FVector(100, 0, 0), FRotator::ZeroRotator);
    }

    TEST_METHOD(EquipWeapon_ShouldAttachToCharacter)
    {
        TestCharacter->EquipWeapon(TestWeapon);

        ASSERT_THAT(IsTrue(TestWeapon->IsAttachedTo(TestCharacter)));
        ASSERT_THAT(AreEqual(TestCharacter, TestWeapon->GetOwner()));
    }

    TEST_METHOD(FireWeapon_ShouldReduceAmmo)
    {
        const int32 InitialAmmo = TestWeapon->GetCurrentAmmo();
        TestWeapon->Fire();

        ASSERT_THAT(AreEqual(InitialAmmo - 1, TestWeapon->GetCurrentAmmo()));
    }

    TEST_METHOD(Reload_WithFullAmmo_ShouldFail)
    {
        TestWeapon->SetAmmo(TestWeapon->GetMaxAmmo());
        const bool ReloadResult = TestWeapon->Reload();

        ASSERT_THAT(IsFalse(ReloadResult));
    }

    TEST_METHOD(WeaponDestroy_Character_ShouldUnequip)
    {
        TestCharacter->EquipWeapon(TestWeapon);
        TestWeapon->Destroy();

        ASSERT_THAT(IsNull(TestCharacter->GetCurrentWeapon()));
    }
};
```

### Best practices
- Always use `FActorTestSpawner` to manage Actor lifetime — it's part of the core CQTest module, no extra plugin needed
- Spawned Actors and the test World are cleaned up automatically by `FActorTestSpawner`'s constructor/destructor; there is no (and no need for a) manual `InitializeWorld()`/`DestroyAllSpawnedActors()` call
- `SpawnActor`/`SpawnActorAt` return references, not pointers, and are guaranteed non-null (they assert otherwise)
- Avoid depending on a specific Actor ID or array index in tests

## Animation Testing

### When to use
- Testing animation playback and blending
- Verifying animation state machine transitions
- Testing animation notify events
- Verifying animation sequences and montages

CQTest has no built-in animation-testing helper class — drive `UAnimInstance`'s real engine API directly. No extra plugin exists (or is needed) for this.

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/ActorTestSpawner.h"

TEST_CLASS(AnimationSystemTest, "Game.Animation")
{
    FActorTestSpawner Spawner;
    ACharacter* TestCharacter = nullptr;
    UAnimInstance* AnimInstance = nullptr;

    BEFORE_EACH()
    {
        TestCharacter = &Spawner.SpawnActor<ACharacter>();
        AnimInstance = TestCharacter->GetMesh()->GetAnimInstance();
    }

    TEST_METHOD(PlayMontage_ShouldStartSuccessfully)
    {
        UAnimMontage* TestMontage = LoadObject<UAnimMontage>(nullptr, TEXT("/Game/Animations/TestMontage"));

        // No CQTest built-in helper for this — call UAnimInstance's real API directly
        const float PlayLength = AnimInstance->Montage_Play(TestMontage);

        ASSERT_THAT(IsTrue(PlayLength > 0.0f));
        ASSERT_THAT(IsTrue(AnimInstance->Montage_IsPlaying(TestMontage)));
    }

    TEST_METHOD(MontageComplete_ShouldTriggerEvent)
    {
        UAnimMontage* TestMontage = LoadObject<UAnimMontage>(nullptr, TEXT("/Game/Animations/TestMontage"));
        bool MontageCompleted = false;

        FOnMontageEnded EndDelegate = FOnMontageEnded::CreateLambda([&](UAnimMontage*, bool /*bInterrupted*/) {
            MontageCompleted = true;
        });
        AnimInstance->Montage_SetEndDelegate(EndDelegate, TestMontage);
        AnimInstance->Montage_Play(TestMontage);

        // Wait for the montage to finish
        AddCommand(new FWaitUntil(*TestRunner, [&]() {
            return MontageCompleted;
        }, FTimespan::FromSeconds(5.0))); // 5 second timeout

        ASSERT_THAT(IsTrue(MontageCompleted));
    }

    TEST_METHOD(StateMachine_Transition_ShouldSucceed)
    {
        // Set the initial state (project-specific AnimInstance API — substitute your own)
        AnimInstance->TrySetAnimationState(EAnimationState::Idle);

        // Trigger the transition
        AnimInstance->SetMovementSpeed(100.0f);

        // Wait for the transition
        AddCommand(new FWaitUntil(*TestRunner, [&]() {
            return AnimInstance->GetCurrentState() == EAnimationState::Running;
        }, FTimespan::FromSeconds(2.0)));

        ASSERT_THAT(AreEqual(EAnimationState::Running, AnimInstance->GetCurrentState()));
    }
};
```

### Best practices
- Use `FWaitUntil` to wait for animation completion instead of a fixed delay
- Register a callback and wait for it to fire when testing notify events
- Animation is asynchronous — give tests enough time to wait
- When testing state machine transitions, verify both intermediate and final states

## Input Testing

### When to use
- Verifying that input actions fire
- Testing input-response logic
- Testing key bindings
- Verifying axis input handling

Input testing support is **not** part of the core CQTest module — it requires enabling the optional `CQTestEnhancedInput` plugin (`Engine/Plugins/Tests/CQTestEnhancedInput/CQTestEnhancedInput.uplugin`) in your `.uproject`'s `Plugins` array first. Use its real public API, `FInputTestActions`/`FTestAction` from `Components/InputTestActions.h` — not a `Helpers/InputTestHelper.h` path, which doesn't exist.

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/MapTestSpawner.h"
#include "Components/InputTestActions.h"

// Keep input-action definitions in a shared file when several tests reuse them
struct FJumpInputAction : public FTestAction
{
    FJumpInputAction()
    {
        InputActionName = TEXT("Jump");
        InputActionValue = true;
    }
};

struct FMoveForwardInputAction : public FTestAction
{
    explicit FMoveForwardInputAction(float AxisValue)
    {
        InputActionName = TEXT("MoveForward");
        InputActionValue = FVector2D(0.f, AxisValue);
    }
};

// FInputTestActions::PerformAction is protected — subclass it to expose the actions your test needs
class FMyCharacterInputActions : public FInputTestActions
{
public:
    explicit FMyCharacterInputActions(APawn* Pawn) : FInputTestActions(Pawn) {}

    void Jump() { PerformAction(FJumpInputAction{}); }
    void MoveForward(float AxisValue) { PerformAction(FMoveForwardInputAction{ AxisValue }); }
};

// EAutomationTestFlags::EditorContext is an enum value, not a type — it cannot be a base
// class. Restricting a TEST_CLASS to a context/filter combination goes through
// TEST_CLASS_WITH_FLAGS instead.
TEST_CLASS_WITH_FLAGS(InputSystemTest, "Game.Input", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
{
    TUniquePtr<FMapTestSpawner> Spawner;
    TUniquePtr<FMyCharacterInputActions> InputActions;
    AMyCharacter* TestCharacter = nullptr;
    float InitialZ = 0.f;

    BEFORE_EACH()
    {
        // Input testing needs a possessed Pawn with a live Enhanced Input mapping context,
        // which only exists once a level with a PlayerStart has loaded — hence FMapTestSpawner
        // instead of FActorTestSpawner here.
        Spawner = MakeUnique<FMapTestSpawner>(TEXT("/Game/Maps/TestLevel"), TEXT("TestLevel"));
        Spawner->AddWaitUntilLoadedCommand(TestRunner);
    }

    TEST_METHOD(JumpAction_ShouldTriggerJump)
    {
        TestCommandBuilder
            .StartWhen([this]() { return Spawner->FindFirstPlayerPawn() != nullptr; })
            .Then([this]() {
                TestCharacter = Cast<AMyCharacter>(Spawner->FindFirstPlayerPawn());
                InputActions = MakeUnique<FMyCharacterInputActions>(TestCharacter);
                InitialZ = TestCharacter->GetActorLocation().Z;
            })
            .Then([this]() { InputActions->Jump(); })
            .Until([this]() { return TestCharacter->GetActorLocation().Z > InitialZ; })
            .Then([this]() { ASSERT_THAT(IsTrue(TestCharacter->IsJumping())); });
    }

    TEST_METHOD(MovementInput_ShouldMoveCharacter)
    {
        FVector StartLocation;

        TestCommandBuilder
            .StartWhen([this]() { return Spawner->FindFirstPlayerPawn() != nullptr; })
            .Then([this, &StartLocation]() {
                TestCharacter = Cast<AMyCharacter>(Spawner->FindFirstPlayerPawn());
                InputActions = MakeUnique<FMyCharacterInputActions>(TestCharacter);
                StartLocation = TestCharacter->GetActorLocation();
            })
            .Then([this]() { InputActions->MoveForward(1.0f); })
            .Until([this, &StartLocation]() {
                return FVector::Distance(StartLocation, TestCharacter->GetActorLocation()) > 100.0f;
            })
            .Then([this]() { InputActions->MoveForward(0.0f); });
    }
};
```

### Best practices
- Input-action names must match the project's input mapping configuration exactly
- Prefer `TestCommandBuilder`/`FWaitUntil` over a fixed delay when waiting for input to take effect
- Reset input state at the end of every test
- For sustained input (e.g. movement), always issue a stop action before the test ends

## Network Testing

Network testing is gated behind `ENABLE_PIE_NETWORK_TEST` (`WITH_EDITOR && (WITH_DEV_AUTOMATION_TESTS || WITH_PERF_AUTOMATION_TESTS)`) — wrap every network test file's contents in `#if ENABLE_PIE_NETWORK_TEST` / `#endif`, matching the real header.

### When to use
- Testing replicated-variable synchronization
- Verifying RPC calls
- Testing multi-client scenarios
- Testing gameplay logic under network conditions

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/PIENetworkComponent.h"

#include "GameFramework/GameModeBase.h"

#if ENABLE_PIE_NETWORK_TEST

// Per-session state, tracked separately on the server and on each client — add a field per
// Actor/value the test needs to reach into once the network session is built
struct FWeaponReplicationState : public FBasePIENetworkComponentState
{
    AMyNetworkActor* ReplicatedActor = nullptr;
};

// NETWORK_TEST_CLASS already bakes in EAutomationTestFlags::EditorContext | ProductFilter —
// no separate TEST_CLASS_WITH_FLAGS call needed
NETWORK_TEST_CLASS(NetworkReplicationTest, "Game.Network")
{
    // TestRunner/TestCommandBuilder/bInitializing come from TBaseTest — every TEST_CLASS has them
    FPIENetworkComponent<FWeaponReplicationState> Network{ TestRunner, TestCommandBuilder, bInitializing };

    BEFORE_EACH()
    {
        FNetworkComponentBuilder<FWeaponReplicationState>()
            .WithClients(2)
            .WithGameMode(AGameModeBase::StaticClass())
            .Build(Network);
    }

    TEST_METHOD(ReplicatedVariable_ShouldSyncToClients)
    {
        const int32 TestValue = 42;

        Network.SpawnAndReplicate<AMyNetworkActor, &FWeaponReplicationState::ReplicatedActor>(
                [TestValue](AMyNetworkActor& ServerActor) { ServerActor.SetReplicatedValue(TestValue); })
            .UntilClients([TestValue](FWeaponReplicationState& ClientState) {
                return ClientState.ReplicatedActor && ClientState.ReplicatedActor->GetReplicatedValue() == TestValue;
            })
            .ThenClients([this, TestValue](FWeaponReplicationState& ClientState) {
                ASSERT_THAT(AreEqual(TestValue, ClientState.ReplicatedActor->GetReplicatedValue()));
            });
    }

    TEST_METHOD(ServerRPC_ShouldExecuteOnServer)
    {
        Network.SpawnAndReplicate<AMyNetworkActor, &FWeaponReplicationState::ReplicatedActor>()
            .ThenClient(0, [](FWeaponReplicationState& ClientState) {
                ClientState.ReplicatedActor->Server_ExecuteRPC();
            })
            .UntilServer([](FWeaponReplicationState& ServerState) {
                return ServerState.ReplicatedActor->HasServerRPCExecuted();
            })
            .ThenServer([this](FWeaponReplicationState& ServerState) {
                ASSERT_THAT(IsTrue(ServerState.ReplicatedActor->HasServerRPCExecuted()));
            });
    }

    TEST_METHOD(ClientRPC_ShouldExecuteOnClient)
    {
        Network.SpawnAndReplicate<AMyNetworkActor, &FWeaponReplicationState::ReplicatedActor>()
            .ThenServer([](FWeaponReplicationState& ServerState) {
                ServerState.ReplicatedActor->Client_ExecuteRPC();
            })
            .UntilClient(0, [](FWeaponReplicationState& ClientState) {
                return ClientState.ReplicatedActor->HasClientRPCExecuted();
            })
            .ThenClient(0, [this](FWeaponReplicationState& ClientState) {
                ASSERT_THAT(IsTrue(ClientState.ReplicatedActor->HasClientRPCExecuted()));
            });
    }
};

#endif // ENABLE_PIE_NETWORK_TEST
```

### Best practices
- `NETWORK_TEST_CLASS` already applies `EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter` — don't add `TEST_CLASS_WITH_FLAGS` on top of it
- `FPIENetworkComponent` must be built via `FNetworkComponentBuilder` before use — a default-constructed one has no server/client state
- Network replication is asynchronous — wait for it with `UntilServer`/`UntilClients`/`UntilClient`, not a fixed delay
- When testing multi-client scenarios, `ThenClients`/`UntilClients` run against every client's state; use `ThenClient(Index, ...)`/`UntilClient(Index, ...)` to target one
- When testing RPCs, verify behavior on both the calling side and the executing side
- No manual teardown call is needed — the component's destructor restores the pre-test state (`FPIENetworkTestStateRestorer`)
- **Needs `IrisCore` linked** — `SpawnAndReplicate` calls into Iris internally; add `"IrisCore"` to your test module's `PrivateDependencyModuleNames` or this compiles but fails to link (`LNK2019` against `UReplicationSystem`/`UObjectReplicationBridge`). See [PIENetworkComponent](test-components.md#pienetworkcomponent) for detail
- `ASSERT_THAT` expands to a call through the `Assert` member `TBaseTest` provides — any `ThenServer`/`ThenClients`/`ThenClient` lambda that uses it must capture `[this]` (or `[this, ...]`), even though the lambda's own parameter is the network state, not the test object. A lambda that only reads/returns from its `NetworkDataType&` parameter (e.g. the `UntilServer`/`UntilClients` predicates above) doesn't need it — only add `this` where `ASSERT_THAT` (or another `this`-only member) is actually called

## Map Testing

### When to use
- Testing functionality inside a specific level
- Verifying level load
- Testing level-specific logic
- Testing Actor interactions within a level

### Template and example
```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif
#include "Components/MapTestSpawner.h"

#include "Kismet/GameplayStatics.h"

// Epic's own boilerplate for FMapTestSpawner uses plain TEST_CLASS — no
// TEST_CLASS_WITH_FLAGS is required by the spawner itself
TEST_CLASS(MapLoadingTest, "Game.Map")
{
    TUniquePtr<FMapTestSpawner> MapSpawner;

    BEFORE_EACH()
    {
        // Loads the map named "TestLevel" from /Game/Maps — must be called outside a latent
        // action, and only queues the load; AddWaitUntilLoadedCommand is what waits for it
        MapSpawner = MakeUnique<FMapTestSpawner>(TEXT("/Game/Maps"), TEXT("TestLevel"));
        MapSpawner->AddWaitUntilLoadedCommand(TestRunner);
    }

    TEST_METHOD(SpawnActorInMap_Success)
    {
        TestCommandBuilder
            .Then([this]() {
                AMyActor& Actor = MapSpawner->SpawnActor<AMyActor>();
                ASSERT_THAT(IsTrue(Actor.IsValidLowLevel()));
            });
    }

    TEST_METHOD(LevelActors_ShouldBePresent)
    {
        TestCommandBuilder
            .Then([this]() {
                TArray<AActor*> FoundActors;
                UGameplayStatics::GetAllActorsOfClass(&MapSpawner->GetWorld(), AMyLevelActor::StaticClass(), FoundActors);

                ASSERT_THAT(IsTrue(FoundActors.Num() > 0));
            });
    }

    TEST_METHOD(GameMode_ShouldBeCorrectType)
    {
        TestCommandBuilder
            .Then([this]() {
                AGameModeBase* GameMode = MapSpawner->GetWorld().GetAuthGameMode();

                ASSERT_THAT(IsNotNull(GameMode));
                ASSERT_THAT(IsTrue(GameMode->IsA(AMyGameMode::StaticClass())));
            });
    }
};
```

### Advanced MapTestSpawner usage

```cpp
// Loads a disposable temporary level instead of a named one on disk — handy when the test
// only needs "some loaded map", not a specific hand-authored one
BEFORE_EACH()
{
    MapSpawner = FMapTestSpawner::CreateFromTempLevel(TestCommandBuilder);
}

TEST_METHOD(SpawnAtSpecificLocation_ShouldSucceed)
{
    TestCommandBuilder
        .Then([this]() {
            const FVector SpawnLocation = FVector(100, 200, 300);
            AMyActor& Actor = MapSpawner->SpawnActorAt<AMyActor>(SpawnLocation, FRotator::ZeroRotator);

            ASSERT_THAT(AreEqual(SpawnLocation, Actor.GetActorLocation()));
        });
}

TEST_METHOD(FindPlayerPawn_ShouldSucceed)
{
    TestCommandBuilder
        .StartWhen([this]() { return MapSpawner->FindFirstPlayerPawn() != nullptr; })
        .Then([this]() { ASSERT_THAT(IsNotNull(MapSpawner->FindFirstPlayerPawn())); });
}
```

### Best practices
- Loading large levels hurts performance — use small, purpose-built test levels
- Level loading is asynchronous — `AddWaitUntilLoadedCommand` (in `BEFORE_EACH`) queues the wait; put assertions that touch the loaded world inside a `TestCommandBuilder.Then(...)` so they run after loading completes, not inline in `BEFORE_EACH`
- No manual unload call exists — `FMapTestSpawner`'s destructor tears the level down; own it with a `TUniquePtr` (or a plain member, RAII either way) rather than calling anything like `UnloadMap()`
- Verify the Actors and GameMode in the level match expectations
