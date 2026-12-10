# Property Specifiers Reference

Complete reference for UPROPERTY(), UFUNCTION(), UCLASS(), USTRUCT(), and UENUM() specifiers in Unreal Engine 5.

---

## UPROPERTY() Specifiers

### Editor Visibility & Editability

| Specifier | Editable | Location |
|-----------|----------|----------|
| `EditAnywhere` | Yes | Instance + archetype Details panels |
| `EditDefaultsOnly` | Yes | Archetype (CDO) Details only |
| `EditInstanceOnly` | Yes | Instance Details only |
| `VisibleAnywhere` | No (read-only) | Instance + archetype Details |
| `VisibleDefaultsOnly` | No | Archetype Details only |
| `VisibleInstanceOnly` | No | Instance Details only |

**None of the above** = property does not appear in the Details panel.

### Blueprint Access

| Specifier | Read | Write |
|-----------|------|-------|
| `BlueprintReadWrite` | Yes | Yes |
| `BlueprintReadOnly` | Yes | No |
| `BlueprintGetter=FuncName` | Custom | No |
| `BlueprintSetter=FuncName` | No | Custom |

### Replication

```cpp
UPROPERTY(ReplicatedUsing=OnRep_Health)
float Health;

void AMyActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMyActor, Health);
    DOREPLIFETIME_CONDITION(AMyActor, bIsAiming, COND_SkipOwner);
    DOREPLIFETIME_CONDITION(AMyActor, PersonalScore, COND_OwnerOnly);
}
```

**Replication Conditions:** `COND_None`, `COND_InitialOnly`, `COND_OwnerOnly`, `COND_SkipOwner`, `COND_SimulatedOnly`, `COND_AutonomousOnly`, `COND_InitialOrOwner`, `COND_Custom`

### Serialization

| Specifier | Effect |
|-----------|--------|
| `Transient` | Not serialized; reset to default on load |
| `DuplicateTransient` | Not copied when duplicated |
| `SaveGame` | Included in `UGameplayStatics::SaveGameToSlot` |
| `NonTransactional` | Not in undo/redo |

### Delegates

| Specifier | Effect |
|-----------|--------|
| `BlueprintAssignable` | Blueprint can bind to this multicast delegate |
| `BlueprintCallable` | Blueprint can call `Broadcast()` |
| `BlueprintAuthorityOnly` | Only authority can bind/call |

### Meta Specifiers

```cpp
UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Stats",
    meta=(
        ClampMin="0.0", ClampMax="100.0",
        UIMin="0.0", UIMax="100.0",
        ToolTip="Character health",
        DisplayName="Health Points",
        EditCondition="bHealthEnabled",
        EditConditionHides,
        AllowPrivateAccess="true"
    ))
float Health;
```

| Meta Key | Effect |
|----------|--------|
| `ClampMin` / `ClampMax` | Hard clamps on numeric input |
| `UIMin` / `UIMax` | Slider range without hard clamp |
| `ToolTip` | Details panel tooltip |
| `DisplayName` | Override displayed name |
| `EditCondition` | Boolean property enabling editing |
| `EditConditionHides` | Hides when condition is false (vs. gray out) |
| `InlineEditConditionToggle` | Checkbox next to another property |
| `AllowPrivateAccess` | Blueprint access to private C++ property |
| `Units="cm"` | Shows unit label in editor |
| `MustImplement` | For `TSubclassOf<>`, limits to interface implementors |
| `MetaClass` | Restricts `UClass*` pickers to a base class |
| `AssetBundles` | Bundle membership for soft refs |
| `NoClear` | Prevents setting object ref to null |
| `ShowOnlyInnerProperties` | Inline struct without group header |
| `Categories` | Restricts FGameplayTag picker to a subtree |
| `GetOptions` | Dynamic FName dropdown picker |

---

## UFUNCTION() Specifiers

### Blueprint

| Specifier | Effect |
|-----------|--------|
| `BlueprintCallable` | Exposed as node with execution pin |
| `BlueprintPure` | No execution pin; no side effects implied |
| `BlueprintNativeEvent` | C++ provides `_Implementation`; Blueprint can override |
| `BlueprintImplementableEvent` | Blueprint must implement; C++ just declares |
| `BlueprintAuthorityOnly` | Only callable from authority |
| `BlueprintCosmetic` | Client-only cosmetic functions |

**BlueprintNativeEvent pattern:**
```cpp
UFUNCTION(BlueprintNativeEvent, Category="Events")
FVector GetSpawnLocation();
virtual FVector GetSpawnLocation_Implementation(); // Always provide in C++
```

### Networking RPCs

| Specifier | Runs On | Direction |
|-----------|---------|-----------|
| `Server` | Server | Client → Server |
| `Client` | Owning client | Server → Client |
| `NetMulticast` | All | Server → All |
| `Reliable` | Guaranteed delivery | — |
| `Unreliable` | Best effort | — |
| `WithValidation` | Requires `_Validate` function | — |

### Other

| Specifier | Effect |
|-----------|--------|
| `Exec` | Callable from in-game console |
| `CallInEditor` | Button in Details panel |
| `meta=(DeprecatedFunction)` | Deprecated marker |
| `meta=(ExpandEnumAsExecs="Result")` | One exec pin per enum value |
| `meta=(Latent, LatentInfo="LatentInfo")` | Async latent action |
| `meta=(HidePin="Target")` | Hides a parameter pin |

---

## UCLASS() Specifiers

| Specifier | Effect |
|-----------|--------|
| `Blueprintable` | Blueprint can subclass |
| `BlueprintType` | Usable as Blueprint variable |
| `NotBlueprintable` | Blocks Blueprint subclassing |
| `Abstract` | Cannot be instantiated directly |
| `Config=<Name>` | Loads Config properties from `Default<Name>.ini` |
| `Transient` | Not serialized |
| `EditInlineNew` | Can be created inline in Details panel |
| `DefaultToInstanced` | Object properties of this class are instanced by default |
| `Within=<ClassName>` | Outer must be of given type |
| `HideCategories=(Cat1)` | Hides listed categories in Details |
| `MinimalAPI` | Exports only type metadata |

---

## USTRUCT()

```cpp
// UE5: ALWAYS use GENERATED_BODY() — GENERATED_USTRUCT_BODY() is deprecated
USTRUCT(BlueprintType)
struct MYGAME_API FWeaponStats
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite) float BaseDamage = 10.f;
};

// DataTable row
USTRUCT(BlueprintType)
struct MYGAME_API FEnemyTableRow : public FTableRowBase
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName EnemyID;
};
```

---

## UENUM()

```cpp
UENUM(BlueprintType)
enum class EGamePhase : uint8
{
    PreGame  UMETA(DisplayName="Pre-Game"),
    InGame   UMETA(DisplayName="In Game"),
    PostGame UMETA(DisplayName="Post-Game"),
    MAX      UMETA(Hidden)  // sentinel; hidden from pickers
};
```

Enums used in replication must be `uint8`.

---

## UInterface

```cpp
UINTERFACE(MinimalAPI, Blueprintable)
class UDamageable : public UInterface { GENERATED_BODY() };

class MYGAME_API IDamageable
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category="Combat")
    void TakeDamage(float Amount, AActor* Instigator);
};

// Checking
if (SomeActor->Implements<UDamageable>())
{
    IDamageable::Execute_TakeDamage(SomeActor, 25.f, this);
}
```
