# CQTest Framework Core Concepts

## Table of Contents
- [Overview](#overview)
- [Test Macros](#test-macros)
- [Assertions](#assertions)
- [Setup and Teardown](#setup-and-teardown)
- [Namespaces and Categories](#namespaces-and-categories)
- [Exception Handling](#exception-handling)

## Overview
CQTest (Code Quality Test) is an extension of Unreal Engine's `FAutomationTestBase` that provides test fixtures and common automation-test commands. Its goal is to simplify writing new tests and to automate the before/after work needed to reset state.

### Core features
- Simplified test macros and syntax
- Automated Setup and Teardown
- Support for Latent Actions (multi-frame operations)
- Component-based design that's easy to extend

> **Shipping guard.** CQTest has no Shipping/Test binaries in an installed engine, so a game module that links it unconditionally fails to package. Link it only for dev configurations and define a guard macro in `<YourGame>.Build.cs` (`WITH_AUTOMATION_TESTS` can't guard the include: it is defined inside `Misc/AutomationTest.h`):
>
> ```csharp
> bool bWithCQTest = Target.Configuration != UnrealTargetConfiguration.Shipping && Target.Configuration != UnrealTargetConfiguration.Test;
> if (bWithCQTest)
> {
>     PrivateDependencyModuleNames.Add("CQTest");
> }
> PrivateDefinitions.Add("MYGAME_WITH_CQTEST=" + (bWithCQTest ? "1" : "0"));
> ```
>
> Every test file then wraps the include in `#if MYGAME_WITH_CQTEST` (rename `MYGAME` to your module). Once a module's Build.cs defines a `*_WITH_CQTEST` macro, `ue-core`'s `check_code_style.py` FAILs any unguarded include in that module.

## Test Macros

### TEST — the basic test macro
Creates a simple test object, suited to standalone tests that don't need shared state.

```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST(MinimalTest, "Game.MyGame")
{
    ASSERT_THAT(IsTrue(true));
}
```

**Parameters:**
- First parameter: the test name (must be a valid C++ identifier)
- Second parameter: the test category/namespace (a dot-separated string)

### TEST_CLASS — the structured test macro
For test objects that need Setup, Teardown, shared state, or grouped tests.

```cpp
#if MYGAME_WITH_CQTEST
#include "CQTest.h"
#endif

TEST_CLASS(MyTest, "Game.MyGame")
{
    bool SetupCalled = false;
    uint32 SomeNumber = 0;

    BEFORE_EACH()
    {
        SetupCalled = true;
        SomeNumber++;
    }

    AFTER_EACH()
    {
        // Clean up resources
    }

    TEST_METHOD(TestMethod)
    {
        ASSERT_THAT(IsTrue(SetupCalled));
    }
};
```

**Available lifecycle methods:**
- `BEFORE_ALL()`: runs once, before all tests (a static method)
- `BEFORE_EACH()`: runs before every test
- `AFTER_EACH()`: runs after every test
- `AFTER_ALL()`: runs once, after all tests (a static method)

### Other test macro variants

| Macro                          | Purpose                                          |
| ------------------------------- | ------------------------------------------------- |
| TEST_CLASS_WITH_ASSERTS        | A test object using a custom asserter              |
| TEST_CLASS_WITH_BASE           | A test object that inherits from a different base  |
| TEST_CLASS_WITH_FLAGS          | A test object using different automation test flags |
| TEST_CLASS_WITH_BASE_AND_FLAGS | Combines a custom base class with custom flags      |

## Assertions

### The core assertion macro
Every assertion is wrapped in the `ASSERT_THAT` macro.

```cpp
// Boolean assertions
ASSERT_THAT(IsTrue(true));
ASSERT_THAT(IsFalse(false));

// Equality assertions
ASSERT_THAT(AreEqual(ExpectedValue, ActualValue));

// Inequality assertion
ASSERT_THAT(AreNotEqual(UnexpectedValue, ActualValue));

// Numeric comparison (if a comparison operator is defined)
ASSERT_THAT(IsLessThan(ActualValue, ExpectedValue));
```

### Asserting on custom types
To use assertions with a custom type, define `==`, `!=`, and a `ToString()` method:

```cpp
struct MyCustomType
{
    int32 Value;

    bool operator==(const MyCustomType& other) const
    {
        return Value == other.Value;
    }

    bool operator!=(const MyCustomType& other) const
    {
        return !(*this == other);
    }

    FString ToString() const
    {
        return FString::Printf(TEXT("%d"), Value);
    }
};

// Using the custom type
TEST_METHOD(CustomTypeTest)
{
    MyCustomType A{42};
    MyCustomType B{42};
    ASSERT_THAT(AreEqual(A, B));
}
```

### Asserting on enums
```cpp
enum struct MyCustomEnum
{
    Red, Green, Blue
};

template<>
FString CQTestConvert::ToString(const MyCustomEnum& Enum)
{
    switch (Enum)
    {
        case MyCustomEnum::Red: return TEXT("Red");
        case MyCustomEnum::Green: return TEXT("Green");
        case MyCustomEnum::Blue: return TEXT("Blue");
        default: return TEXT("Unknown");
    }
}

TEST_METHOD(EnumTest)
{
    ASSERT_THAT(AreEqual(MyCustomEnum::Red, MyCustomEnum::Red));
}
```

## Setup and Teardown

### BEFORE_EACH and AFTER_EACH
Called automatically before and after every test method:

```cpp
TEST_CLASS(ActorLifecycleTest, "Game.Actor")
{
    AMyActor* TestActor = nullptr;

    BEFORE_EACH()
    {
        // Create the Actor before every test
        TestActor = NewObject<AMyActor>();
        TestActor->Initialize();
    }

    AFTER_EACH()
    {
        // Clean up the Actor after every test
        if (TestActor)
        {
            TestActor->Destroy();
        }
    }

    TEST_METHOD(Actor_Initialization_IsSuccessful)
    {
        ASSERT_THAT(IsTrue(TestActor->IsInitialized()));
    }
};
```

### BEFORE_ALL and AFTER_ALL
Run exactly once, at the start and end of the whole test run:

```cpp
TEST_CLASS(ResourceTest, "Game.Resource")
{
    static UResourceManager* ResourceManager;

    BEFORE_ALL()
    {
        // Load shared resources (levels, config, etc.)
        ResourceManager = UResourceManager::Get();
        ResourceManager->LoadAllResources();
    }

    AFTER_ALL()
    {
        // Release shared resources
        if (ResourceManager)
        {
            ResourceManager->UnloadAllResources();
        }
    }

    TEST_METHOD(Resource_Access_ShouldSucceed)
    {
        ASSERT_THAT(IsNotNull(ResourceManager));
    }
};
```

### Setup/Teardown notes
- BEFORE_EACH/AFTER_EACH are non-static methods and can access instance members
- BEFORE_ALL/AFTER_ALL are static methods — they can only access static members or resources managed statically
- Data members reset to their initial value between tests
- AFTER_EACH still runs even if the test fails, so resource cleanup is guaranteed

## Namespaces and Categories

### Naming convention
Test categories are dot-separated strings. The recommended shape is:
```
<Module>.<Subsystem>.<Feature>.<Scenario>
```

**Examples:**
```
"Game.Weapon.Fire.Reload"
"Game.Character.Movement.Jump"
"Game.UI.HUD.Display"
```

### Discovering and running tests
In the Unreal Editor:
1. Open Tools → Sessions Frontend
2. Tests are grouped by their namespace
3. You can filter and run tests by namespace

## Exception Handling

### Exception support
Not every platform supports exceptions, so CQTest offers several ways to handle failures:

#### Option 1: exceptions (only on platforms that support them)
```cpp
TEST_METHOD(ExceptionExample)
{
    if (!Condition)
    {
        throw std::runtime_error("Condition failed");
    }
}
```

#### Option 2: return `[[nodiscard]] bool` (the default recommendation)
```cpp
[[nodiscard]] bool ValidateCondition()
{
    return ExpectedValue == ActualValue;
}

TEST_METHOD(ValidateTest)
{
    ASSERT_THAT(ValidateCondition());
}
```

#### Option 3: use `ASSERT_THAT` for early return
```cpp
TEST_METHOD(MultiStepTest)
{
    ASSERT_THAT(AreEqual(Step1Result, Expected));
    ASSERT_THAT(AreEqual(Step2Result, Expected));
    ASSERT_THAT(AreEqual(Step3Result, Expected));
}
```

### Exception-handling best practices
- Prefer the `ASSERT_THAT` macro — it handles early return automatically
- Helper functions should return `[[nodiscard]] bool` to encourage callers to check the result
- Throwing is fine on platforms that support exceptions, but it hurts cross-platform compatibility
- The default implementation uses `[[nodiscard]] bool` paired with `ASSERT_THAT`
