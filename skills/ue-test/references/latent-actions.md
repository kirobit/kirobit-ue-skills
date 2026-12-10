# Latent Actions

## Table of Contents
- [Overview](#overview)
- [FExecute](#fexecute)
- [FWaitUntil](#fwaituntil)
- [FWaitDelay](#fwaitdelay)
- [FRunSequence](#frunsequence)
- [TestCommandBuilder](#testcommandbuilder)

## Overview
CQTest supports Latent Actions (asynchronous operations), letting a test run across multiple frames. Each Latent Action must finish before the next one runs. If an assertion fails inside a Latent Action, no further Latent Actions run, but AFTER_EACH is still called.

`FWaitUntil`/`FWaitDelay`/`FExecute` all take a `FAutomationTestBase& TestRunner` as their first constructor argument, and any timeout as `TOptional<FTimespan>`/`FTimespan` — not a bare `float`. Inside a `TEST`/`TEST_CLASS` body, `TestRunner` resolves to the generated test class's own `TTestRunner<AsserterType>*` (a pointer, static member) rather than the `FAutomationTestBase&` reference `TBaseTest` separately declares under the same name — the derived class's member shadows it. Pass `*TestRunner` (dereferenced) wherever a `FAutomationTestBase&` is expected.

## FExecute

### Purpose
Runs a one-shot operation — the most basic Latent Action.

### When to use
- Initialization
- Firing an event
- Setting test state
- Running cleanup logic

### Main constructor
```cpp
FExecute(FAutomationTestBase& InTestRunner, TFunction<void()> Func, const TCHAR* InDescription = nullptr, ECQTestFailureBehavior InFailureBehavior = ECQTestFailureBehavior::Skip);
```

### Example
```cpp
TEST_CLASS(LatentActionTest, "Game.Latent")
{
    int32 CallCount = 0;

    TEST_METHOD(BasicExecute_ShouldRunOnce)
    {
        CallCount = 0;

        // Queue a one-shot command
        AddCommand(new FExecute(*TestRunner, [&]() {
            CallCount++;
        }));

        ASSERT_THAT(AreEqual(1, CallCount));
    }

    TEST_METHOD(MultipleExecute_ShouldRunInOrder)
    {
        TArray<int32> ExecutionOrder;

        AddCommand(new FExecute(*TestRunner, [&]() {
            ExecutionOrder.Add(1);
        }));

        AddCommand(new FExecute(*TestRunner, [&]() {
            ExecutionOrder.Add(2);
        }));

        AddCommand(new FExecute(*TestRunner, [&]() {
            ExecutionOrder.Add(3);
        }));

        ASSERT_THAT(AreEqual(1, ExecutionOrder[0]));
        ASSERT_THAT(AreEqual(2, ExecutionOrder[1]));
        ASSERT_THAT(AreEqual(3, ExecutionOrder[2]));
    }

    TEST_METHOD(ExecuteWithAssertion_ShouldFailOnError)
    {
        AddCommand(new FExecute(*TestRunner, [&]() {
            ASSERT_THAT(IsTrue(false)); // This assertion fails
        }));

        AddCommand(new FExecute(*TestRunner, [&]() {
            CallCount++; // This line never runs
        }));

        // CallCount stays 0 because the second FExecute never ran
        ASSERT_THAT(AreEqual(0, CallCount));
    }
};
```

### Using it in Setup/Teardown
```cpp
TEST_CLASS(ExecuteInSetupTeardown, "Game.Latent")
{
    int32 SetupCount = 0;
    int32 TeardownCount = 0;

    BEFORE_EACH()
    {
        SetupCount = 0;
        TeardownCount = 0;

        // A Latent Action inside Setup
        AddCommand(new FExecute(*TestRunner, [&]() {
            SetupCount++;
        }));
    }

    AFTER_EACH()
    {
        // A Latent Action inside Teardown (runs after the test)
        AddCommand(new FExecute(*TestRunner, [&]() {
            TeardownCount++;
        }));

        // Note: Latent Actions inside AFTER_EACH run after the test method
        ASSERT_THAT(AreEqual(2, TeardownCount)); // 1 from Setup + 1 from the test
    }

    TEST_METHOD(TestExecution)
    {
        ASSERT_THAT(AreEqual(1, SetupCount)); // Setup already ran

        AddCommand(new FExecute(*TestRunner, [&]() {
            TeardownCount++; // Runs before AFTER_EACH
        }));
    }
};
```

## FWaitUntil

### Purpose
Keeps running across multiple frames until a condition is met or the timeout is exceeded. If the timeout expires with the condition still unmet, the test fails.

### When to use
- Waiting for an Actor to spawn or be destroyed
- Waiting for animation playback to finish
- Waiting for network replication to sync
- Waiting for a state-machine transition
- Waiting for an async operation to finish

### Main constructor
```cpp
FWaitUntil(FAutomationTestBase& InTestRunner, TFunction<bool()> Query, TOptional<FTimespan> Timeout = CQTest::DefaultTimeout, const TCHAR* InDescription = nullptr);
```

### Basic usage
```cpp
TEST_CLASS(WaitUntilTest, "Game.Latent")
{
    bool OperationComplete = false;

    TEST_METHOD(WaitUntil_ConditionMet_ShouldPass)
    {
        OperationComplete = false;

        // Kick off an async operation
        AsyncTask(ENamedThreads::GameThread, [&]() {
            // Simulate async work (finishes after 1 second)
            FPlatformProcess::Sleep(1.0f);
            OperationComplete = true;
        });

        // Wait for the condition, 5 second timeout
        AddCommand(new FWaitUntil(*TestRunner, [&]() {
            return OperationComplete;
        }, FTimespan::FromSeconds(5.0)));

        ASSERT_THAT(IsTrue(OperationComplete));
    }

    TEST_METHOD(WaitUntil_Timeout_ShouldFail)
    {
        OperationComplete = false;

        // OperationComplete is never set to true

        // Waits until timeout (0.5 seconds)
        AddCommand(new FWaitUntil(*TestRunner, [&]() {
            return OperationComplete;
        }, FTimespan::FromSeconds(0.5)));

        // This line never runs — the FWaitUntil above times out and fails
        ASSERT_THAT(IsTrue(false));
    }
};
```

### Real-world examples

#### Waiting for an Actor to spawn
```cpp
TEST_METHOD(SpawnActor_WaitUntilReady_ShouldSucceed)
{
    AMyActor* SpawnedActor = nullptr;

    // Spawn the Actor asynchronously
    AsyncTask(ENamedThreads::GameThread, [&]() {
        SpawnedActor = GetWorld()->SpawnActor<AMyActor>(FVector::ZeroVector);
    });

    // Wait for the Actor to be spawned
    AddCommand(new FWaitUntil(*TestRunner, [&]() {
        return SpawnedActor != nullptr && SpawnedActor->IsValidLowLevel();
    }, FTimespan::FromSeconds(2.0)));

    ASSERT_THAT(IsNotNull(SpawnedActor));
}
```

#### Waiting for an animation to finish
```cpp
TEST_METHOD(Animation_Complete_ShouldWaitUntilFinished)
{
    UAnimMontage* Montage = LoadObject<UAnimMontage>(nullptr, TEXT("/Game/Animations/Attack"));

    // Play the animation
    AnimInstance->Montage_Play(Montage);

    // Wait for playback to finish
    AddCommand(new FWaitUntil(*TestRunner, [&]() {
        return AnimInstance->Montage_GetIsStopped(Montage);
    }, FTimespan::FromSeconds(5.0)));

    // Verify the animation finished
    ASSERT_THAT(IsTrue(AnimInstance->Montage_GetIsStopped(Montage)));
}
```

#### Waiting for network replication
```cpp
TEST_METHOD(Network_Replication_ShouldSync)
{
    ServerActor->SetReplicatedValue(42);

    // Wait for the value to replicate to the client
    AddCommand(new FWaitUntil(*TestRunner, [&]() {
        return ClientActor->GetReplicatedValue() == 42;
    }, FTimespan::FromSeconds(3.0)));

    ASSERT_THAT(AreEqual(42, ClientActor->GetReplicatedValue()));
}
```

### Notes
- Prefer `FWaitUntil` over `FWaitDelay` for more stable tests
- Pick a reasonable timeout — too short causes false failures, too long slows the suite down
- The lambda should return quickly and never block
- The condition should become true on some frame and stay true
- Omitting the `Timeout` argument falls back to `CQTest::DefaultTimeout` (`NullOpt`), which resolves to the engine's default command timeout

## FWaitDelay

### Purpose
Waits for a fixed duration before continuing.

### When to use
- **Not recommended** in general — a fixed delay introduces test flakiness
- Only when you genuinely need to wait a fixed amount of time
- For testing time-based logic specifically

### Main constructor
```cpp
FWaitDelay(FAutomationTestBase& InTestRunner, FTimespan Timeout, const TCHAR* InDescription = nullptr);
```

### Example
```cpp
TEST_METHOD(WaitDelay_Basic_ShouldPass)
{
    float StartTime = GetWorld()->GetTimeSeconds();

    // Wait 1 second
    AddCommand(new FWaitDelay(*TestRunner, FTimespan::FromSeconds(1.0)));

    float CurrentTime = GetWorld()->GetTimeSeconds();
    ASSERT_THAT(IsTrue(CurrentTime - StartTime >= 1.0f));
}
```

### Warning
**FWaitDelay is unreliable**:
- A fixed delay can make a test flaky under performance variance
- On a slow machine, the test may time out and fail
- On a fast machine, the test wastes time waiting longer than necessary

### Recommended alternative
Use `FWaitUntil` in place of most fixed delays:

```cpp
// Not recommended: fixed delay
AddCommand(new FWaitDelay(*TestRunner, FTimespan::FromSeconds(2.0)));
ASSERT_THAT(IsTrue(OperationComplete));

// Recommended: wait for the condition
AddCommand(new FWaitUntil(*TestRunner, [&]() {
    return OperationComplete;
}, FTimespan::FromSeconds(2.0)));
ASSERT_THAT(IsTrue(OperationComplete));
```

## FRunSequence

### Purpose
Ensures a group of Latent Actions runs in order, only starting the next one once every prior action has finished.

### When to use
- Several async operations must run in a strict order
- You need to enforce dependencies between operations
- State needs to be shared across multiple steps

### Main constructors
```cpp
FRunSequence(const TArray<TSharedPtr<IAutomationLatentCommand>>& ToAdd);

template <class... Cmds>
FRunSequence(Cmds... Commands); // forwards to the array constructor above
```

`FRunSequence` stores `TSharedPtr<IAutomationLatentCommand>` elements, not raw pointers — build each step with `MakeShared<...>(*TestRunner, ...)`, not `new`.

### Example
```cpp
TEST_CLASS(RunSequenceTest, "Game.Latent")
{
    TArray<int32> ExecutionOrder;
    bool Step1Complete = false;
    bool Step2Complete = false;
    bool Step3Complete = false;

    TEST_METHOD(Sequence_ShouldExecuteInOrder)
    {
        // Build the sequence
        AddCommand(new FRunSequence({
            MakeShared<FExecute>(*TestRunner, [&]() {
                ExecutionOrder.Add(1);
                Step1Complete = true;
            }),
            MakeShared<FWaitUntil>(*TestRunner, [&]() {
                return Step1Complete;
            }),
            MakeShared<FExecute>(*TestRunner, [&]() {
                ExecutionOrder.Add(2);
                Step2Complete = true;
            }),
            MakeShared<FWaitUntil>(*TestRunner, [&]() {
                return Step2Complete;
            }),
            MakeShared<FExecute>(*TestRunner, [&]() {
                ExecutionOrder.Add(3);
                Step3Complete = true;
            })
        }));

        // Verify the execution order
        ASSERT_THAT(AreEqual(3, ExecutionOrder.Num()));
        ASSERT_THAT(AreEqual(1, ExecutionOrder[0]));
        ASSERT_THAT(AreEqual(2, ExecutionOrder[1]));
        ASSERT_THAT(AreEqual(3, ExecutionOrder[2]));
    }

    TEST_METHOD(Sequence_WithOperations_ShouldCompleteAll)
    {
        AActor* Actor = nullptr;
        bool Initialized = false;
        bool Activated = false;

        AddCommand(new FRunSequence({
            MakeShared<FExecute>(*TestRunner, [&]() {
                Actor = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
            }),
            MakeShared<FWaitUntil>(*TestRunner, [&]() {
                return Actor != nullptr && Actor->IsValidLowLevel();
            }),
            MakeShared<FExecute>(*TestRunner, [&]() {
                Actor->SetActorLocation(FVector(100, 0, 0));
                Initialized = true;
            }),
            MakeShared<FWaitUntil>(*TestRunner, [&]() {
                return Actor->GetActorLocation().X > 50;
            }),
            MakeShared<FExecute>(*TestRunner, [&]() {
                Actor->Activate();
                Activated = true;
            })
        }));

        ASSERT_THAT(IsTrue(Initialized));
        ASSERT_THAT(IsTrue(Activated));
    }
};
```

### Notes
- If any step in the sequence fails, the rest of the sequence stops
- A sequence improves readability but isn't required
- For simple cases, chaining `AddCommand` calls directly is fine

## TestCommandBuilder

### Purpose
A fluent command-builder API for chaining together and configuring Latent Actions. `TestCommandBuilder` is a member of type `FTestCommandBuilder` that every `TEST_CLASS`/`TEST` provides automatically, already bound to the test's `TestRunner` — unlike raw `AddCommand(new FWaitUntil(...))`, you don't pass `TestRunner` yourself when calling it.

### Available commands

| Command                          | Purpose                                  |
| --------------------------------- | ----------------------------------------- |
| `Do(lambda)`                     | Adds an FExecute command                  |
| `Then(lambda)`                   | Adds an FExecute command (semantic alias) |
| `Until(lambda, Timeout = CQTest::DefaultTimeout)` | Adds an FWaitUntil command  |
| `StartWhen(lambda, Timeout = CQTest::DefaultTimeout)` | Blocks the rest of the chain until the condition is met |
| `WaitDelay(FTimespan)`           | Adds an FWaitDelay command (not recommended) |
| `OnTearDown(lambda)`             | Cleanup command run when the test ends     |
| `CleanUpWith(lambda)`            | Same as OnTearDown                         |

`Until`/`StartWhen`'s `Timeout` parameter is `TOptional<FTimespan>`, same as `FWaitUntil`'s — pass `FTimespan::FromSeconds(...)`, not a bare `float`.

### Basic usage

#### Simple chain
```cpp
TEST_METHOD(CommandBuilder_BasicChain_ShouldExecute)
{
    int32 Step1Called = false;
    int32 Step2Called = false;
    int32 Step3Called = false;

    TestCommandBuilder
        .Do([&]() {
            Step1Called = true;
        })
        .Then([&]() {
            ASSERT_THAT(IsTrue(Step1Called)); // Step 1 already ran
            Step2Called = true;
        })
        .Until([&]() {
            ASSERT_THAT(IsTrue(Step2Called)); // Step 2 already ran
            Step3Called = true;
            return true;
        });

    ASSERT_THAT(IsTrue(Step1Called));
    ASSERT_THAT(IsTrue(Step2Called));
    ASSERT_THAT(IsTrue(Step3Called));
}
```

#### Waiting on a condition with Until
```cpp
TEST_METHOD(CommandBuilder_WaitUntil_ShouldPass)
{
    AMyActor* Actor = nullptr;
    bool ActorReady = false;

    TestCommandBuilder
        .Do([&]() {
            Actor = GetWorld()->SpawnActor<AMyActor>(FVector::ZeroVector);
        })
        .Until([&]() {
            if (Actor && Actor->IsValidLowLevel())
            {
                ActorReady = true;
                return true;
            }
            return false;
        }, FTimespan::FromSeconds(2.0)); // 2 second timeout

    ASSERT_THAT(IsTrue(ActorReady));
}
```

#### A complex workflow
```cpp
TEST_METHOD(CommandBuilder_ComplexWorkflow_ShouldSucceed)
{
    ACharacter* Player = nullptr;
    UAnimMontage* Montage = nullptr;
    bool AnimationStarted = false;
    bool AnimationCompleted = false;

    TestCommandBuilder
        // 1. Spawn the character
        .Do([&]() {
            Player = GetWorld()->SpawnActor<ACharacter>(FVector::ZeroVector);
        })
        // 2. Wait for the character to be ready
        .Until([&]() {
            return Player != nullptr && Player->IsValidLowLevel();
        }, FTimespan::FromSeconds(2.0))
        // 3. Play the animation
        .Do([&]() {
            Montage = LoadObject<UAnimMontage>(nullptr, TEXT("/Game/Animations/Attack"));
            Player->PlayAnimMontage(Montage);
            AnimationStarted = true;
        })
        // 4. Wait for the animation to start
        .Until([&]() {
            return AnimationStarted && Player->GetMesh()->GetAnimInstance()->IsAnyMontagePlaying();
        }, FTimespan::FromSeconds(1.0))
        // 5. Wait for the animation to finish
        .Until([&]() {
            AnimationCompleted = !Player->GetMesh()->GetAnimInstance()->IsAnyMontagePlaying();
            return AnimationCompleted;
        }, FTimespan::FromSeconds(5.0))
        // 6. Verify the final state
        .Then([&]() {
            ASSERT_THAT(IsTrue(AnimationCompleted));
        });
}
```

### Cleanup commands

#### OnTearDown
Runs cleanup when the test ends — good for releasing resources:

```cpp
TEST_METHOD(CommandBuilder_OnTearDown_ShouldCleanup)
{
    AActor* TempActor = nullptr;
    bool CleanupCalled = false;

    TestCommandBuilder
        .Do([&]() {
            TempActor = GetWorld()->SpawnActor<AActor>(FVector::ZeroVector);
        })
        .OnTearDown([&]() {
            if (TempActor)
            {
                TempActor->Destroy();
                CleanupCalled = true;
            }
        })
        .Then([&]() {
            ASSERT_THAT(IsNotNull(TempActor));
        });

    // The OnTearDown code runs automatically once the test finishes
    ASSERT_THAT(IsTrue(CleanupCalled));
}
```

#### Multiple cleanup commands
```cpp
TEST_METHOD(CommandBuilder_MultipleCleanup_ShouldExecuteInReverseOrder)
{
    int32 CleanupOrder = 0;
    TArray<int32> ExecutionOrder;

    TestCommandBuilder
        .Do([&]() {
            // Test logic
        })
        .OnTearDown([&]() {
            ExecutionOrder.Add(1);
            CleanupOrder++;
        })
        .OnTearDown([&]() {
            ExecutionOrder.Add(2);
            CleanupOrder++;
        })
        .OnTearDown([&]() {
            ExecutionOrder.Add(3);
            CleanupOrder++;
        });

    // Cleanup commands run in reverse order (3, 2, 1)
    ASSERT_THAT(AreEqual(3, ExecutionOrder.Num()));
    ASSERT_THAT(AreEqual(3, ExecutionOrder[0])); // Last one added runs first
    ASSERT_THAT(AreEqual(2, ExecutionOrder[1]));
    ASSERT_THAT(AreEqual(1, ExecutionOrder[2]));
}
```

### TestCommandBuilder vs. manual AddCommand

| Aspect          | TestCommandBuilder        | Manual AddCommand                |
| --------------- | -------------------------- | --------------------------------- |
| Readability      | High (method chaining)      | Medium                            |
| Flexibility      | Medium                      | High                               |
| Best fit         | Simple to moderate cases    | Complex cases, conditional branches |

```cpp
// Using TestCommandBuilder (recommended for simple cases)
TestCommandBuilder
    .Do([&]() { Step1(); })
    .Then([&]() { Step2(); })
    .Until([&]() { return Step3Complete(); });

// Using manual AddCommand (more flexible) — remember *TestRunner is required
if (ConditionA)
{
    AddCommand(new FExecute(*TestRunner, [&]() { StepA1(); }));
    AddCommand(new FWaitUntil(*TestRunner, [&]() { return StepA1Complete(); }));
}
else if (ConditionB)
{
    AddCommand(new FExecute(*TestRunner, [&]() { StepB1(); }));
    AddCommand(new FWaitUntil(*TestRunner, [&]() { return StepB1Complete(); }));
}
AddCommand(new FExecute(*TestRunner, [&]() { FinalStep(); }));
```

### Best practices
1. **Prefer FWaitUntil**: avoid fixed delays for more stable tests
2. **Pick sensible timeouts**: size them to how long the operation actually takes
3. **Use TestCommandBuilder**: improves readability for sequential operations, and you don't have to thread `TestRunner` through by hand
4. **Use OnTearDown**: guarantees resource cleanup, even when the test fails
5. **Keep lambdas simple**: avoid complex logic inside them
6. **Avoid nesting Latent Actions**: the framework doesn't support adding a new Latent Action from inside one

## Putting it together

### A full gameplay-loop test
```cpp
TEST_CLASS(GameplayFlowTest, "Game.Gameplay")
{
    ACharacter* Player = nullptr;
    AEnemy* Enemy = nullptr;
    UAnimMontage* AttackMontage = nullptr;
    bool PlayerSpawned = false;
    bool EnemySpawned = false;
    bool AttackStarted = false;
    bool AttackCompleted = false;
    bool EnemyDamaged = false;

    BEFORE_EACH()
    {
        // Load assets
        AttackMontage = LoadObject<UAnimMontage>(nullptr, TEXT("/Game/Animations/Attack"));
    }

    TEST_METHOD(CompleteGameplayFlow_ShouldSucceed)
    {
        TestCommandBuilder
            // Step 1: spawn the player
            .Do([&]() {
                Player = GetWorld()->SpawnActor<ACharacter>(FVector::ZeroVector);
            })
            // Step 2: wait for the player to be ready
            .Until([&]() {
                if (Player && Player->IsValidLowLevel())
                {
                    PlayerSpawned = true;
                    return true;
                }
                return false;
            }, FTimespan::FromSeconds(2.0))
            // Step 3: spawn the enemy
            .Do([&]() {
                Enemy = GetWorld()->SpawnActor<AEnemy>(FVector(200, 0, 0));
            })
            // Step 4: wait for the enemy to be ready
            .Until([&]() {
                if (Enemy && Enemy->IsValidLowLevel())
                {
                    EnemySpawned = true;
                    return true;
                }
                return false;
            }, FTimespan::FromSeconds(2.0))
            // Step 5: player attacks
            .Do([&]() {
                Player->PlayAnimMontage(AttackMontage);
                AttackStarted = true;
            })
            // Step 6: wait for the animation to start
            .Until([&]() {
                return AttackStarted && Player->GetMesh()->GetAnimInstance()->IsAnyMontagePlaying();
            }, FTimespan::FromSeconds(1.0))
            // Step 7: wait for the attack to land on the enemy
            .Until([&]() {
                if (Enemy && Enemy->GetHealth() < 100.0f)
                {
                    EnemyDamaged = true;
                    return true;
                }
                return false;
            }, FTimespan::FromSeconds(2.0))
            // Step 8: wait for the animation to finish
            .Until([&]() {
                AttackCompleted = !Player->GetMesh()->GetAnimInstance()->IsAnyMontagePlaying();
                return AttackCompleted;
            }, FTimespan::FromSeconds(3.0))
            // Step 9: verify the outcome
            .Then([&]() {
                ASSERT_THAT(IsTrue(PlayerSpawned));
                ASSERT_THAT(IsTrue(EnemySpawned));
                ASSERT_THAT(IsTrue(AttackStarted));
                ASSERT_THAT(IsTrue(AttackCompleted));
                ASSERT_THAT(IsTrue(EnemyDamaged));
                ASSERT_THAT(IsTrue(Enemy->GetHealth() < 100.0f));
            })
            // Cleanup
            .OnTearDown([&]() {
                if (Player)
                {
                    Player->Destroy();
                }
                if (Enemy)
                {
                    Enemy->Destroy();
                }
            });
    }
};
```
