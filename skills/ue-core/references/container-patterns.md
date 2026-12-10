# Container Patterns

Detailed patterns, performance notes, and advanced usage for TArray, TMap, TSet, TOptional, and related UE containers.

## Performance Comparison

| Operation | TArray | TMap | TSet |
|-----------|--------|------|------|
| Add | O(1) amortized | O(1) amortized | O(1) amortized |
| Find/Contains | O(n) | O(1) avg | O(1) avg |
| Remove by value | O(n) | O(1) avg | O(1) avg |
| Remove by index | O(n) (shift) | — | — |
| Iteration | O(n), cache-friendly | O(n), sparse | O(n), sparse |

**Guidelines:**
- `TArray` when: ordered, index-based, frequent iteration, small N
- `TMap` when: key-based lookup, O(1) find matters, order irrelevant
- `TSet` when: uniqueness enforced, fast membership test, no associated value

---

## TArray — Ordered Dynamic Array

### Construction & Capacity

```cpp
TArray<int32> Numbers;
TArray<int32> FromInit = { 1, 2, 3, 4, 5 };
Numbers.Reserve(64);          // Pre-allocate without changing Num()
Numbers.SetNum(10);           // Resize, default-initialize new elements
Numbers.SetNumZeroed(10);     // Resize, zero-initialize
Numbers.Reset();              // Clear all, keep capacity (no realloc)
Numbers.Empty();              // Clear all, free allocation
```

### Adding

```cpp
Names.Add(TEXT("Alpha"));
Names.Emplace(TEXT("Beta"));        // Construct in-place — prefer for complex types
Names.AddUnique(TEXT("Alpha"));     // No-op if already present (O(n) search)
Names.Insert(TEXT("First"), 0);     // Insert at index — shifts subsequent elements
Names.Append(Extra);               // Append another array
```

### Removal

```cpp
TArray<int32> V = { 1, 2, 3, 2, 4 };
V.Remove(2);          // All occurrences, order-preserving, O(n)
V.RemoveSwap(3);      // All occurrences, unordered (swaps with last), O(1) each
V.RemoveAt(0);        // By index, order-preserving, O(n)
V.RemoveAtSwap(0);    // By index, unordered, O(1)
V.RemoveSingle(4);    // First occurrence only
V.RemoveAll([](int32 N) { return N % 2 == 0; });    // Predicate, order-preserving
V.RemoveAllSwap([](int32 N) { return N < 0; });     // Predicate, unordered
```

### Search

```cpp
int32 Idx  = Names.Find(TEXT("Beta"));   // INDEX_NONE if not found
bool bHas  = Names.Contains(TEXT("Alpha"));
FString* P = Names.FindByPredicate([](const FString& S) { return S.StartsWith(TEXT("G")); });
int32 GIdx = Names.IndexOfByPredicate([](const FString& S) { return S.Len() > 4; });
TArray<FString> Long = Names.FilterByPredicate([](const FString& S) { return S.Len() > 4; });
```

### Iteration — Safe Removal

```cpp
// Safe removal: iterate backwards
for (int32 i = Actors.Num() - 1; i >= 0; --i)
{
    if (!IsValid(Actors[i]))
    {
        Actors.RemoveAtSwap(i);
    }
}

// Iterator with inline removal
for (auto It = Actors.CreateIterator(); It; ++It)
{
    if (!IsValid(*It))
    {
        It.RemoveCurrent();
    }
}
```

### Sorting

```cpp
Numbers.Sort();                                               // operator< ascending
Numbers.Sort([](int32 A, int32 B) { return A > B; });        // Descending
Numbers.StableSort([](int32 A, int32 B) { return A < B; });  // Preserves equal-element order
```

### Fixed-Size Inline Allocation

```cpp
TArray<int32, TInlineAllocator<8>> SmallList; // Heap-free for ≤8 elements
TArray<int32, TFixedAllocator<16>> FixedList; // Hard limit — asserts on overflow

// TSet form:
TSet<FName, DefaultKeyFuncs<FName>, TInlineSetAllocator<16>> Tags;
```

**Use when:**
- The expected count is small and known at design time (nearby enemies, hit results, overlapping components)
- The container is on the stack (local variable in a function, not a member)
- You want to avoid heap allocations for performance-critical code paths

**Notes:**
- Exceeding the inline capacity moves ALL existing elements to the heap — the inline buffer is fully abandoned.
- If the container is a member variable (on the heap), the inline buffer is also heap-allocated — you still avoid the secondary allocation for the element array, but not the object allocation itself.
- `TFixedAllocator<N>` asserts on overflow instead — use when you can guarantee the maximum count.

---

## TMap — Hash Map

```cpp
TMap<FName, float> WeaponDamage;
WeaponDamage.Add(FName("Rifle"), 35.f);
WeaponDamage.Emplace(FName("Pistol"), 20.f);

float& RifleRef = WeaponDamage.FindOrAdd(FName("Rifle")); // Inserts default if absent
float* DmgPtr   = WeaponDamage.Find(FName("Rifle"));       // nullptr if absent
float  GrnDmg   = WeaponDamage.FindRef(FName("Grenade"));  // Default value if absent
bool   bHas     = WeaponDamage.Contains(FName("Rifle"));
WeaponDamage.Remove(FName("Pistol"));

// Iteration
for (const TPair<FName, float>& Pair : WeaponDamage)
{
    UE_LOG(LogTemp, Log, TEXT("%s = %.1f"), *Pair.Key.ToString(), Pair.Value);
}

// Iterator with removal
for (auto It = WeaponDamage.CreateIterator(); It; ++It)
{
    if (It.Value() <= 0.f)
    {
        It.RemoveCurrent();
    }
}
```

### Custom Key Hashing

```cpp
struct FItemKey
{
    FName Category;
    int32 Tier;
    bool operator==(const FItemKey& Other) const { return Category == Other.Category && Tier == Other.Tier; }
};
inline uint32 GetTypeHash(const FItemKey& Key)
{
    return HashCombine(GetTypeHash(Key.Category), GetTypeHash(Key.Tier));
}
TMap<FItemKey, float> ItemValues;
```

---

## TSet — Hash Set

```cpp
TSet<FName> Tags;
Tags.Add(FName("Flying"));
Tags.Add(FName("Flying")); // No-op — already present
bool bFlying = Tags.Contains(FName("Flying"));
Tags.Remove(FName("Flying"));

// Set operations
TSet<FName> Intersect = A.Intersect(B);
TSet<FName> Union     = A.Union(B);
TSet<FName> Diff      = A.Difference(B);
```

---

## TOptional

```cpp
TOptional<int32> MaybeLevel;
if (MaybeLevel.IsSet()) { int32 L = MaybeLevel.GetValue(); }
int32 Safe = MaybeLevel.Get(1);  // Default 1 if not set
MaybeLevel = 5;
MaybeLevel.Reset();

// From function
TOptional<FVector> FindSpawnPoint(const FString& Zone)
{
    if (Zone.IsEmpty()) return {}; // NullOpt
    return FVector(100.f, 200.f, 0.f);
}
```

---

## TVariant — Type-Safe Tagged Union

```cpp
TVariant<int32, float, FString> Value;
Value.Set<FString>(TEXT("Hello"));
if (Value.IsType<FString>()) { const FString& Str = Value.Get<FString>(); }
```

**Visit** — use `TOverloaded` with explicit per-type lambdas. `LexToString(V)` fails when `V` is `FString`; always handle each type explicitly:

```cpp
Visit(TOverloaded{
    [](int32          V) { UE_LOG(LogTemp, Log, TEXT("%d"),  V); },
    [](float          V) { UE_LOG(LogTemp, Log, TEXT("%f"),  V); },
    [](const FString& V) { UE_LOG(LogTemp, Log, TEXT("%s"), *V); },
}, Value);
```

**When to use:** type-safe state discriminants, heterogeneous return types, sum types without inheritance overhead.

---

## UPROPERTY-Compatible Container Rules

```cpp
// Correct: TArray of TObjectPtr for GC-tracked arrays
UPROPERTY()
TArray<TObjectPtr<UMyObject>> ManagedObjects;

// Correct: TMap with value-type key
UPROPERTY()
TMap<FName, TObjectPtr<UDataAsset>> AssetRegistry;

// WRONG: nested TArray as UPROPERTY
UPROPERTY()
TArray<TArray<int32>> Matrix; // Compile error

// WORKAROUND: wrap inner array
USTRUCT(BlueprintType)
struct FIntRow { GENERATED_BODY() UPROPERTY() TArray<int32> Values; };
UPROPERTY()
TArray<FIntRow> Matrix;
```
