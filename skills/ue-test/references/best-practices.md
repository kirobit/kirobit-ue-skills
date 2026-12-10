# Test Best Practices

## Table of Contents
- [Overview](#overview)
- [Test Naming](#test-naming)
- [Test Independence](#test-independence)
- [Assertion Usage](#assertion-usage)
- [Resource Management](#resource-management)
- [Performance](#performance)
- [Maintainability](#maintainability)
- [Common Pitfalls](#common-pitfalls)

## Overview
Writing high-quality tests takes more than knowing the CQTest framework — it also takes good habits. Solid testing habits improve maintainability, stability, and readability.

## Test Naming

### Basic principle
A test name should clearly describe the behavior under test and the expected outcome.

### Naming format
Recommended: `Scenario_ExpectedBehavior` or `SubjectUnderTest_Action_ExpectedResult`

### Naming examples

#### ✅ Good names
```cpp
TEST_METHOD(FireWeapon_ShouldReduceAmmo)                    // Clearly states scenario and outcome
TEST_METHOD(Character_Jump_ShouldReachTargetHeight)          // Clear verb and expectation
TEST_METHOD(Inventory_AddItem_WhenFull_ShouldFail)           // Includes the condition and outcome
TEST_METHOD(Network_Replication_ShouldSyncToAllClients)      // Describes the technical detail

TEST_CLASS(PlayerHealthTests, "Game.Character.Health")         // Plural form for the TEST_CLASS
```

#### ❌ Bad names
```cpp
TEST_METHOD(Test1)                                            // Meaningless
TEST_METHOD(HealthTest)                                        // No behavior described
TEST_METHOD(DoSomething)                                       // Too vague
TEST_METHOD(MyTest)                                             // Conveys nothing

TEST_CLASS(Tests, "Game")                                       // Category is far too broad
```

### Category naming
Test category strings should follow a hierarchy:

```
<Module>.<Subsystem>.<Feature>.<Scenario>
```

**Examples:**
```cpp
// Weapon system tests
TEST(WeaponFire, "Game.Weapon.Fire")
TEST(WeaponReload, "Game.Weapon.Reload")

// Character movement tests
TEST(CharacterWalk, "Game.Character.Movement.Walk")
TEST(CharacterRun, "Game.Character.Movement.Run")

// UI system tests
TEST(HealthBarUpdate, "Game.UI.HUD.HealthBar")
TEST(MinimapRender, "Game.UI.Minimap")
```

### Naming checklist
- [ ] The test name clearly describes the feature under test
- [ ] The test name states the expected behavior
- [ ] The test name is a valid C++ identifier (for the `TEST` macro)
- [ ] The category uses dots to separate hierarchy levels
- [ ] The name avoids redundant words like "Test"
- [ ] The name avoids numeric suffixes (Test1, Test2, etc.)

## Test Independence

### Basic principle
Every test should be independent — it must not depend on the execution order or state of any other test.

### Independence examples

#### ✅ Independent tests
```cpp
TEST_CLASS(InventoryTests, "Game.Inventory")
{
    UInventoryComponent* Inventory = nullptr;

    BEFORE_EACH()
    {
        // A fresh Inventory for every test
        Inventory = NewObject<UInventoryComponent>();
        Inventory->Initialize();
    }

    AFTER_EACH()
    {
        // Clean up after every test
        if (Inventory)
        {
            Inventory->Cleanup();
        }
    }

    TEST_METHOD(AddItem_WithSpace_ShouldSucceed)
    {
        const int32 InitialCount = Inventory->GetItemCount();
        Inventory->AddItem(ItemData);
        ASSERT_THAT(AreEqual(InitialCount + 1, Inventory->GetItemCount()));
    }

    TEST_METHOD(RemoveItem_ExistingItem_ShouldSucceed)
    {
        Inventory->AddItem(ItemData); // Add the item independently
        const int32 InitialCount = Inventory->GetItemCount();
        Inventory->RemoveItem(ItemData);
        ASSERT_THAT(AreEqual(InitialCount - 1, Inventory->GetItemCount()));
    }
};
```

#### ❌ Non-independent tests
```cpp
TEST_CLASS(InventoryTests, "Game.Inventory")
{
    UInventoryComponent* Inventory = nullptr;
    bool SetupCalled = false;

    BEFORE_ALL()  // ❌ Runs only once, before all tests
    {
        Inventory = NewObject<UInventoryComponent>();
        Inventory->Initialize();
        SetupCalled = true;
    }

    TEST_METHOD(AddItem_ShouldSucceed)
    {
        ASSERT_THAT(IsTrue(SetupCalled));
        Inventory->AddItem(ItemData);
        ASSERT_THAT(AreEqual(1, Inventory->GetItemCount()));
    }

    TEST_METHOD(RemoveItem_ShouldSucceed)
    {
        // ❌ Depends on the outcome of the AddItem test
        ASSERT_THAT(AreEqual(1, Inventory->GetItemCount()));
        Inventory->RemoveItem(ItemData);
        ASSERT_THAT(AreEqual(0, Inventory->GetItemCount()));
    }
};
```

### Resetting state
Make sure every test starts from consistent state:

```cpp
TEST_CLASS(PlayerStateTests, "Game.Player")
{
    APlayerController* Player = nullptr;
    int32 TestNumber = 0;  // ❌ This variable persists across tests

    BEFORE_EACH()
    {
        Player = NewObject<APlayerController>();
        Player->PlayerState = NewObject<APlayerState>();
        TestNumber = 0;  // ✅ Reset it explicitly
    }

    TEST_METHOD(Test1)
    {
        TestNumber++;
        ASSERT_THAT(AreEqual(1, TestNumber));
    }

    TEST_METHOD(Test2)
    {
        // Without the reset, TestNumber could still be 1 here
        ASSERT_THAT(AreEqual(0, TestNumber));
    }
};
```

### Independence checklist
- [ ] Every test can run on its own
- [ ] Tests don't depend on execution order
- [ ] BEFORE_EACH is used instead of BEFORE_ALL (unless truly needed)
- [ ] All shared state is reset in BEFORE_EACH
- [ ] Tests don't depend on external state (e.g. globals)
- [ ] The suite still passes when run in a random order

## Assertion Usage

### Choosing an assertion
Use whichever assertion type best matches the intent.

### Assertion types

#### Boolean assertions
```cpp
// Simple truth checks
ASSERT_THAT(IsTrue(Value > 0));
ASSERT_THAT(IsFalse(Value == 0));

// Null checks
ASSERT_THAT(IsNotNull(Actor));
ASSERT_THAT(IsNull(DestroyedActor));
```

#### Equality assertions
```cpp
// Numeric comparison
ASSERT_THAT(AreEqual(ExpectedValue, ActualValue));

// String comparison
ASSERT_THAT(AreEqual(ExpectedString, ActualString));

// Custom types (must implement operator==)
MyCustomType A{42};
MyCustomType B{42};
ASSERT_THAT(AreEqual(A, B));
```

### Assertion best practices

#### ✅ Good assertion usage
```cpp
TEST_METHOD(HealthCalculation_ShouldBeCorrect)
{
    const float Damage = 25.0f;
    const float InitialHealth = 100.0f;
    const float ExpectedHealth = 75.0f;

    Player->TakeDamage(Damage, FDamageEvent(), nullptr, nullptr);

    // ✅ Explicit expected-vs-actual comparison
    ASSERT_THAT(AreEqual(ExpectedHealth, Player->GetHealth()));
}

TEST_METHOD(InventoryCapacity_ShouldBeRespected)
{
    const int32 MaxCapacity = 100;
    const int32 InitialLoad = 90;
    const int32 ItemWeight = 15;

    Inventory->SetMaxCapacity(MaxCapacity);
    Inventory->SetCurrentLoad(InitialLoad);

    // ✅ Use a boolean assertion to check a condition
    ASSERT_THAT(IsFalse(Inventory->CanAddItem(ItemWeight)));
}
```

#### ❌ Poor assertion usage
```cpp
TEST_METHOD(HealthCalculation)
{
    Player->TakeDamage(25.0f, FDamageEvent(), nullptr, nullptr);

    // ❌ The intent of the assertion is unclear
    ASSERT_THAT(IsTrue(Player->GetHealth() < 100.0f));

    // ❌ Magic numbers
    ASSERT_THAT(AreEqual(75.0f, Player->GetHealth()));

    // ❌ An overly complex expression
    ASSERT_THAT(IsTrue(Player->GetHealth() > 0 && Player->GetHealth() < 100 && Player->IsAlive()));
}
```

#### Keep a by-value result in a local before pointing into it

A `Find*` helper that returns a pointer into a struct's array dangles when the struct is a temporary: the temporary dies at the end of the full expression, and the pointer reads garbage (an `FName` comes back as `UE.Source.OnPlay_695`).

```cpp
// Pointer into a temporary -- dangles on the next line
const FMemberInfo* onPlay = FindMember(UMyToolset::GetGraph(asset).Inputs, TEXT("Trigger"));

// Local owns the data for as long as the pointer is used
const FGraphInfo graph = UMyToolset::GetGraph(asset);
const FMemberInfo* onPlay = FindMember(graph.Inputs, TEXT("Trigger"));
```

### Assertion messages
Give failures useful context:

```cpp
TEST_METHOD(PlayerSpawn_ShouldSucceed)
{
    // ❌ No context
    ASSERT_THAT(IsNotNull(Player));

    // ✅ Meaningful variable names and context
    APlayerController* SpawnedPlayer = UGameplayStatics::SpawnPlayerController(
        GetWorld(),
        0
    );
    ASSERT_THAT(IsNotNull(SpawnedPlayer));
}
```

### Assertion checklist
- [ ] The most appropriate assertion type is used
- [ ] Assertions state a clear expected value
- [ ] Avoid complex expressions inside an assertion
- [ ] A failing assertion points quickly to the problem
- [ ] Every test has at least one assertion
- [ ] The number of assertions is reasonable (more isn't automatically better)

## Resource Management

### Basic principle
Every allocated resource must be released correctly after the test, even if the test fails.

### Resource management examples

#### ✅ Correct resource management
```cpp
TEST_CLASS(ActorLifecycleTest, "Game.Actor")
{
    TArray<AActor*> SpawnedActors;

    BEFORE_EACH()
    {
        SpawnedActors.Empty();
    }

    AFTER_EACH()
    {
        // ✅ Make sure every Actor gets destroyed
        for (AActor* Actor : SpawnedActors)
        {
            if (Actor && Actor->IsValidLowLevel())
            {
                Actor->Destroy();
            }
        }
        SpawnedActors.Empty();
    }

    TEST_METHOD(SpawnMultipleActors_ShouldCleanup)
    {
        for (int32 i = 0; i < 10; i++)
        {
            AActor* Actor = GetWorld()->SpawnActor<AActor>(FVector(i * 100, 0, 0));
            SpawnedActors.Add(Actor);
            ASSERT_THAT(IsNotNull(Actor));
        }
    }
};
```

#### Cleaning up with Latent Actions
```cpp
TEST_METHOD(LatentCleanup_ShouldSucceed)
{
    AActor* Actor = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);

    TestCommandBuilder
        .Do([&]() {
            // Test logic
        })
        .OnTearDown([&]() {
            // ✅ Make sure the Actor gets destroyed
            if (Actor && Actor->IsValidLowLevel())
            {
                Actor->Destroy();
            }
        });
}
```

#### Using smart pointers
```cpp
TEST_METHOD(SmartPointer_ShouldAutoCleanup)
{
    // ✅ TSharedPtr manages the resource automatically
    TSharedPtr<MyCustomObject> Object = MakeShared<MyCustomObject>();
    Object->Initialize();

    ASSERT_THAT(IsTrue(Object->IsInitialized()));
    // Released automatically when it goes out of scope
}
```

### Resource management checklist
- [ ] Every allocation has a matching release
- [ ] Resources are cleaned up in AFTER_EACH or OnTearDown
- [ ] Cleanup still runs even when the test fails
- [ ] Smart pointers are used for resource ownership where it makes sense
- [ ] No memory leaks (verified with a memory tool)
- [ ] Cleanup correctness is verified

## Performance

### Basic principle
Tests should run fast without sacrificing reliability.

### Performance tips

#### 1. Use FWaitUntil instead of FWaitDelay
```cpp
// ❌ Slow: fixed delay
AddCommand(new FWaitDelay(*TestRunner, FTimespan::FromSeconds(2.0)));
ASSERT_THAT(IsTrue(OperationComplete));

// ✅ Fast: wait for the condition
AddCommand(new FWaitUntil(*TestRunner, [&]() {
    return OperationComplete;
}, FTimespan::FromSeconds(2.0)));
ASSERT_THAT(IsTrue(OperationComplete));
```

#### 2. Reduce asset loading
```cpp
TEST_CLASS(ResourceLoadingTest, "Game.Resource")
{
    static UDataTable* CachedDataTable;  // ✅ Cache the asset

    BEFORE_ALL()
    {
        // Load it exactly once
        CachedDataTable = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/TestData"));
    }

    TEST_METHOD(DataLookup_ShouldSucceed)
    {
        // ✅ Reuse the cached data
        FTestRow* Row = CachedDataTable->FindRow<FTestRow>(TEXT("Row1"), TEXT(""));
        ASSERT_THAT(IsNotNull(Row));
    }
};
```

#### 3. Avoid unnecessary Actor spawns
```cpp
TEST_METHOD(ActorTest_ShouldReuseActor)
{
    // ❌ Spawning a new Actor for every check
    AActor* Actor1 = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
    ASSERT_THAT(IsNotNull(Actor1));
    Actor1->Destroy();

    AActor* Actor2 = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
    ASSERT_THAT(IsNotNull(Actor2));
    Actor2->Destroy();

    // ✅ Reuse a single Actor
    AActor* Actor = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
    ASSERT_THAT(IsNotNull(Actor));

    // Run several checks against it...
    ASSERT_THAT(IsTrue(Actor->IsValidLowLevel()));
    ASSERT_THAT(AreEqual(FVector::ZeroVector, Actor->GetActorLocation()));

    Actor->Destroy();
}
```

#### 4. Keep the test scope small
```cpp
TEST_METHOD(NetworkTest_ShouldUseMinimalClients)
{
    // ❌ Testing with every client
    NetworkComponent.Initialize(1, 10);  // 10 clients — slow

    // ✅ Only as many as the test actually needs
    NetworkComponent.Initialize(1, 2);   // 2 clients — fast
}
```

### Performance checklist
- [ ] Test run time is reasonable (typically < 5 seconds)
- [ ] No unnecessary fixed delays
- [ ] Resources are reused rather than reloaded
- [ ] Test scope is kept small (client count, Actor count, etc.)
- [ ] Lightweight test assets are used
- [ ] Slow tests are considered for a separate test suite

## Maintainability

### Basic principle
Tests should be easy to read, change, and extend.

### Maintainability tips

#### 1. Use helper methods
```cpp
TEST_CLASS(PlayerMovementTest, "Game.Character")
{
    ACharacter* Player = nullptr;

    BEFORE_EACH()
    {
        Player = NewObject<ACharacter>();
    }

    // ✅ Extract shared logic
    bool MovePlayerTo(const FVector& Location)
    {
        Player->SetActorLocation(Location);
        return Player->GetActorLocation().Equals(Location, 0.1f);
    }

    TEST_METHOD(MoveForward_ShouldSucceed)
    {
        ASSERT_THAT(IsTrue(MovePlayerTo(FVector(100, 0, 0))));
    }

    TEST_METHOD(MoveRight_ShouldSucceed)
    {
        ASSERT_THAT(IsTrue(MovePlayerTo(FVector(0, 100, 0))));
    }
};
```

#### 2. Use clear variable names
```cpp
TEST_METHOD(WeaponSystem_ShouldCalculateCorrectly)
{
    // ❌ Unclear variable names
    float a = 100.0f;
    float b = 25.0f;
    float c = a - b;

    // ✅ Clear variable names
    const float InitialAmmo = 100.0f;
    const float AmmoConsumed = 25.0f;
    const float RemainingAmmo = InitialAmmo - AmmoConsumed;

    ASSERT_THAT(AreEqual(RemainingAmmo, Weapon->GetAmmo()));
}
```

#### 3. Organize related tests
```cpp
// ✅ Organized by feature
TEST_CLASS(WeaponFireTests, "Game.Weapon.Fire") { /* ... */ };
TEST_CLASS(WeaponReloadTests, "Game.Weapon.Reload") { /* ... */ };
TEST_CLASS(WeaponUpgradeTests, "Game.Weapon.Upgrade") { /* ... */ };

// ✅ Organized by test type
TEST_CLASS(UnitTests, "Game.Math")
{
    TEST_METHOD(Addition_ShouldBeCorrect) { /* ... */ }
    TEST_METHOD(Multiplication_ShouldBeCorrect) { /* ... */ }
};

TEST_CLASS(IntegrationTests, "Game.Character")
{
    TEST_METHOD(CombatFlow_ShouldWork) { /* ... */ }
    TEST_METHOD(LevelUp_ShouldAwardXP) { /* ... */ }
};
```

#### 4. Comment complex logic
```cpp
TEST_METHOD(ComplexLogic_ShouldBeCorrect)
{
    // Testing the equip flow:
    // 1. Player equips a weapon
    // 2. Verify the weapon's stats apply to the character
    // 3. Verify the previous weapon gets unequipped
    // 4. Verify inventory space updates

    const int32 ExpectedDamage = 100;
    const int32 ExpectedInventorySpace = 5;

    Player->EquipWeapon(Weapon);

    ASSERT_THAT(AreEqual(ExpectedDamage, Player->GetTotalDamage()));
    ASSERT_THAT(IsNull(Player->GetPreviousWeapon()));
    ASSERT_THAT(AreEqual(ExpectedInventorySpace, Inventory->GetAvailableSpace()));
}
```

### Maintainability checklist
- [ ] Test code is easy to read
- [ ] Variable and function names are meaningful
- [ ] Shared logic is extracted into helper methods
- [ ] Comments are added where they're needed
- [ ] Related tests are grouped together
- [ ] Duplicate code is avoided

## Common Pitfalls

### Pitfall 1: depending on execution order
```cpp
// ❌ Wrong: Test2 depends on Test1
TEST_METHOD(Test1) { Value = 42; }
TEST_METHOD(Test2) { ASSERT_THAT(AreEqual(42, Value)); }

// ✅ Right: every test stands alone
TEST_METHOD(Test1)
{
    const int32 TestValue = 42;
    ASSERT_THAT(AreEqual(42, TestValue));
}
```

### Pitfall 2: forgetting to clean up resources
```cpp
// ❌ Wrong: the Actor is never destroyed
TEST_METHOD(ActorTest)
{
    AActor* Actor = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
    // Forgot to destroy the Actor
}

// ✅ Right: cleanup is guaranteed
TEST_METHOD(ActorTest)
{
    AActor* Actor = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
    // Test logic...

    Actor->Destroy();
}
```

### Pitfall 3: using a fixed delay
```cpp
// ❌ Wrong: FWaitDelay
AddCommand(new FWaitDelay(*TestRunner, FTimespan::FromSeconds(2.0)));
ASSERT_THAT(IsTrue(OperationComplete));

// ✅ Right: FWaitUntil
AddCommand(new FWaitUntil(*TestRunner, [&]() {
    return OperationComplete;
}, FTimespan::FromSeconds(2.0)));
```

### Pitfall 4: overusing BEFORE_ALL
```cpp
// ❌ Wrong: BEFORE_ALL lets state leak between tests
BEFORE_ALL()
{
    Player = NewObject<ACharacter>();
    Player->SetHealth(50);  // State persists across tests
}

// ✅ Right: use BEFORE_EACH
BEFORE_EACH()
{
    Player = NewObject<ACharacter>();
    Player->SetHealth(100);  // Every test starts from the same state
}
```

### Pitfall 5: ignoring a failure result
```cpp
// ❌ Wrong: a possible failure is never checked
bool Result = Player->TryPerformAction();
// Result is never verified

// ✅ Right: verify the result
bool Result = Player->TryPerformAction();
ASSERT_THAT(IsTrue(Result));
```

### Pitfalls checklist
- [ ] Tests don't depend on execution order
- [ ] All resources are cleaned up correctly
- [ ] Fixed delays are avoided
- [ ] BEFORE_EACH is used instead of BEFORE_ALL where appropriate
- [ ] Every operation that can fail is verified
- [ ] Tests avoid using random numbers

## Summary

Key points for writing high-quality tests:
1. **Clear naming**: makes a test's intent obvious at a glance
2. **Independence**: every test can run on its own
3. **Appropriate assertions**: use the assertion type that best fits
4. **Resource management**: make sure resources are released correctly
5. **Performance**: fast, reliable tests
6. **Maintainability**: code that's easy to understand and change
7. **Avoiding pitfalls**: know the common mistakes and steer clear of them

Following these practices leads to reliable, fast, and maintainable test code.
