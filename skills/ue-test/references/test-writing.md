# CQTest — Writing Tests

## Part 1: Writing Tests (CQTest)

### Prerequisites
CQTest module must be in your `Build.cs`:
```csharp
PrivateDependencyModuleNames.AddRange(new string[] { "CQTest" });
```

### Quick Select — Pick the Right Test Type

| Scenario | Macro | See |
|---|---|---|
| Simple logic/assertions | `TEST` | Basic Example below |
| Grouped tests with Setup/Teardown | `TEST_CLASS` | Structured Example below |
| Actor spawning/lifecycle | `TEST_CLASS` + `FActorTestSpawner` | [test-types.md](test-types.md#actor-testing), [test-components.md](test-components.md#actortestspawner) |
| Animation testing | `TEST_CLASS` + hand-rolled `FTimeline`/`UAnimInstance` (no CQTest built-in) | [test-types.md](test-types.md#animation-testing) |
| Input testing | `TEST_CLASS` + `FInputTestActions` (requires `CQTestEnhancedInput` plugin) | [test-types.md](test-types.md#input-testing), [test-components.md](test-components.md#inputtestactions) |
| Network/PIE testing | `TEST_CLASS` + `PIENetworkComponent` | [test-types.md](test-types.md#network-testing), [test-components.md](test-components.md#pienetworkcomponent) |
| Map-based testing | `TEST_CLASS` + `MapTestSpawner` | [test-types.md](test-types.md#map-testing), [test-components.md](test-components.md#maptestspawner) |

### Basic Example — `TEST` Macro

```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST(MySimpleTest, "Game.MyModule")
{
    ASSERT_THAT(IsTrue(true));
    ASSERT_THAT(AreEqual(42, CalculateValue()));
}
```

### Structured Example — `TEST_CLASS` Macro

```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST_CLASS(StaminaTest, "Game.Components.Stamina")
{
    UStaminaComponent* StaminaComp = nullptr;

    BEFORE_EACH()
    {
        StaminaComp = NewObject<UStaminaComponent>();
    }

    AFTER_EACH()
    {
        if (StaminaComp)
        {
            StaminaComp->MarkAsGarbage();
        }
    }

    TEST_METHOD(InitialStamina_ShouldEqualMax)
    {
        // NOTE: Use IsNear() for float comparisons — AreEqual() is blocked by static_assert
        ASSERT_THAT(IsNear(100.f, StaminaComp->CurrentStamina, KINDA_SMALL_NUMBER));
    }

    TEST_METHOD(Consume_ShouldReduceStamina)
    {
        ASSERT_THAT(IsTrue(StaminaComp->ConsumeStamina(30.f)));
        ASSERT_THAT(IsNear(70.f, StaminaComp->CurrentStamina, KINDA_SMALL_NUMBER));
    }
};
```

### Usage Flow
1. Select test type and template from Quick Select
2. Replace namespace, class name, and test method names
3. Fill in `BEFORE_EACH` / `AFTER_EACH` and assertions
4. For multi-frame logic, use Latent Actions (see references)
5. Build and run with runner script

### CQTest References (Deep Dive)
- **CQTest Core Concepts**: [cqtest-framework.md](cqtest-framework.md) — TEST/TEST_CLASS macros, assertions, setup/teardown, naming, exception handling
- **Test Types**: [test-types.md](test-types.md) — Detailed examples for Actor, Animation, Input, Network, Map tests
- **Test Components**: [test-components.md](test-components.md) — ActorTestSpawner, MapTestSpawner, PIENetworkComponent, InputTestActions, CQTestSlateComponent, CQTestAssetHelper
- **Latent Actions**: [latent-actions.md](latent-actions.md) — FExecute, FWaitUntil, FWaitDelay, FRunSequence, TestCommandBuilder
- **Best Practices**: [best-practices.md](best-practices.md) — Naming, independence, assertions, resource management, performance, common pitfalls
- **Templates & Helpers**: no standalone template files — each reference file above holds full, compile-checked examples to copy from directly
