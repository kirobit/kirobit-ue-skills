# Delegate Patterns

Unreal Engine delegate system — declaration macros, binding methods, and safety practices.

## Choosing the Right Type

| Type | Bindings | Blueprint | When to Use |
|------|----------|-----------|-------------|
| `DECLARE_DELEGATE` | 1 | No | Internal single-owner callback |
| `DECLARE_MULTICAST_DELEGATE` | N | No | Internal multi-listener events |
| `DECLARE_TS_MULTICAST_DELEGATE` | N | No | Cross-thread broadcasting |
| `DECLARE_DYNAMIC_DELEGATE` | 1 | Yes | Blueprint-assignable single callback |
| `DECLARE_DYNAMIC_MULTICAST_DELEGATE` | N | Yes | Blueprint-bindable events (**most common**) |
| `DECLARE_DELEGATE_RetVal` | 1 | No | Query callbacks with return values |

## Declaration Macros

```cpp
// No params
DECLARE_DELEGATE(FOnActivated);
DECLARE_MULTICAST_DELEGATE(FOnGameStarted);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnGameStartedDynamic);

// With params (up to 9)
DECLARE_DELEGATE_OneParam(FOnItemPickedUp, AActor*);
DECLARE_DELEGATE_TwoParams(FOnDamageDealt, float, AActor*);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnHealthChanged, float, float);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnHealthChangedDynamic, float, CurrentHealth, float, MaxHealth);

// Return value (single binding only)
DECLARE_DELEGATE_RetVal(bool, FOnValidateTarget);
DECLARE_DELEGATE_RetVal_OneParam(float, FOnCalculateDamage, float);
```

## Binding Methods

| Method | Lifetime Safety | Use |
|--------|----------------|-----|
| `BindUObject(obj, func)` | Auto-unbinds if object GC'd | Most common for UObject |
| `BindWeakLambda(obj, lambda)` | Auto-unbinds if object GC'd | Lambda that captures UObjects |
| `BindLambda(lambda)` | Manual cleanup required | Stateless or non-UObject lambdas |
| `BindRaw(ptr, func)` | Manual cleanup required | Non-UObject raw pointers |
| `BindSP(sharedPtr, func)` | Weak ref auto-check | `TSharedPtr` types |
| `AddUObject(obj, func)` | Auto-unbinds if object GC'd | Multicast equivalent |
| `AddWeakLambda(obj, lambda)` | Auto-unbinds if object GC'd | Multicast lambda |
| `AddDynamic(obj, func)` | Auto | Dynamic delegate — requires `UFUNCTION()` |

## Static Single Delegate

```cpp
FOnItemPickedUp OnPickup;

// Bind
OnPickup.BindUObject(this, &AMyCharacter::HandlePickup);
OnPickup.BindLambda([this](AActor* Item)
{
    UE_LOG(LogTemp, Log, TEXT("Picked up: %s"), *Item->GetName());
});

// Execute
OnPickup.ExecuteIfBound(SomeActor);  // Safe — no-op if not bound
// OnPickup.Execute(SomeActor);      // Asserts if not bound — avoid in production

// Clear
OnPickup.Unbind();
bool bBound = OnPickup.IsBound();
```

## Static Multicast Delegate

```cpp
FOnHealthChanged HealthChanged;

// Add/remove with handle
FDelegateHandle H = HealthChanged.AddUObject(this, &AMyHUD::OnHealthChanged);
HealthChanged.AddLambda([](float Current, float Max)
{
    // ...
});
HealthChanged.Broadcast(75.f, 100.f);
HealthChanged.Remove(H);            // Remove by handle
HealthChanged.RemoveAll(this);      // Remove all bindings for this object
```

## Dynamic Multicast Delegate (Most Common)

```cpp
// Declaration (before UCLASS, or in header above the class)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnHealthChangedDynamic, float, CurrentHealth, float, MaxHealth);

UCLASS()
class AMyCharacter : public ACharacter
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintAssignable, Category="Events")
    FOnHealthChangedDynamic OnHealthChanged;
};

// Binding — target function MUST be UFUNCTION()
OnHealthChanged.AddDynamic(this, &AMyCharacter::HandleHealthChange);
OnHealthChanged.RemoveDynamic(this, &AMyCharacter::HandleHealthChange);
OnHealthChanged.Broadcast(75.f, 100.f);
```

## Health Component Example (Full Pattern)

```cpp
// HealthComponent.h
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnHealthChanged, float, CurrentHealth, float, MaxHealth);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnDied);

UCLASS()
class UHealthComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintAssignable) FOnHealthChanged OnHealthChanged;
    UPROPERTY(BlueprintAssignable) FOnDied OnDied;

    void ApplyDamage(float Amount);

private:
    float CurrentHealth = 100.f;
    float MaxHealth = 100.f;
};

// HealthComponent.cpp
void UHealthComponent::ApplyDamage(float Amount)
{
    CurrentHealth = FMath::Clamp(CurrentHealth - Amount, 0.f, MaxHealth);
    OnHealthChanged.Broadcast(CurrentHealth, MaxHealth);
    if (CurrentHealth <= 0.f)
    {
        OnDied.Broadcast();
    }
}
```

## FTimeline Delegates — Always Dynamic

`FOnTimelineFloat` and `FOnTimelineEvent` (used with `FTimeline::AddInterpFloat` and
`FTimeline::SetTimelineFinishedFunc`) are declared as `DECLARE_DYNAMIC_DELEGATE*`:

```cpp
DECLARE_DYNAMIC_DELEGATE( FOnTimelineEvent );
DECLARE_DYNAMIC_DELEGATE_OneParam( FOnTimelineFloat, float, Output );
```

This means:
- **`BindUObject` does NOT compile** — dynamic delegates do not have this method.
- **`BindUFunction` is required**, and the bound function must carry `UFUNCTION()`.
- Private callback functions still need `UFUNCTION()` even though they are never called
  from Blueprint.

```cpp
// WRONG - compile error: 'BindUObject' is not a member of 'FOnTimelineFloat'
FOnTimelineFloat cb;
cb.BindUObject(this, &AMyActor::OnTick);

// CORRECT
UFUNCTION() void OnTick(float alpha); // in header
FOnTimelineFloat cb;
cb.BindUFunction(this, FName("OnTick"));
```

## Safety Rules

1. **Use `ExecuteIfBound()`** not `Execute()` — prevents crashes on unbound delegates
2. **Remove bindings in `EndPlay()` or `NativeDestruct()`** before object destruction
3. **`BindUObject` / `AddUObject`** provide automatic weak reference checking — prefer over `BindRaw`
4. **Store `FDelegateHandle`** when adding lambdas to multicast delegates — needed for removal
5. **Dynamic delegates require `UFUNCTION()`** on the target function — compile error or crash otherwise
6. **Never broadcast from a destructor** — bound objects may already be partially destroyed

## Cleanup Pattern (BeginPlay / EndPlay)

```cpp
void AMyActor::BeginPlay()
{
    Super::BeginPlay();
    if (HealthComp)
    {
        HealthComp->OnHealthChanged.AddDynamic(this, &AMyActor::HandleHealthChange);
    }
}

void AMyActor::EndPlay(const EEndPlayReason::Type Reason)
{
    if (HealthComp)
    {
        HealthComp->OnHealthChanged.RemoveDynamic(this, &AMyActor::HandleHealthChange);
    }
    Super::EndPlay(Reason);
}
```
