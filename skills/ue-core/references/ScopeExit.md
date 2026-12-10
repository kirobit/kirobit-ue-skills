# ON_SCOPE_EXIT — Deferred Cleanup

`ON_SCOPE_EXIT` is a macro included via `CoreMinimal.h`. It defers a block of code to run when the enclosing scope exits — whether by normal flow, early return, or exception.

## Basic Usage

```cpp
ON_SCOPE_EXIT
{
    UE_LOG(LogTemp, Log, TEXT("Always runs on scope exit"));
};
if (!IsValid(Target)) { return; }  // scope-exit still fires
```

## Common Use Cases

### File / handle cleanup

```cpp
FArchive* Writer = IFileManager::Get().CreateFileWriter(*FilePath);
ON_SCOPE_EXIT { delete Writer; };
// ... write data — Writer is always deleted on exit
```

### Log / timing guard

```cpp
const double StartTime = FPlatformTime::Seconds();
ON_SCOPE_EXIT
{
    UE_LOG(LogTemp, Log, TEXT("Elapsed: %.3fs"), FPlatformTime::Seconds() - StartTime);
};
```

### Per-iteration cleanup inside a loop

```cpp
for (auto& Item : Items)
{
    ON_SCOPE_EXIT { Item.MarkProcessed(); };
    if (!Item.IsValid()) { continue; }  // MarkProcessed still called
    // ... process Item
}
```

## Nesting Rules

Inner guards execute first:

```cpp
ON_SCOPE_EXIT { UE_LOG(LogTemp, Log, TEXT("Outer")); };  // runs second
ON_SCOPE_EXIT { UE_LOG(LogTemp, Log, TEXT("Inner")); };  // runs first
```

## When NOT to Use

- Prefer destructor-based RAII for resource types (i.e. write a proper `FScopedX` wrapper) when the pattern repeats more than once.
- Do not use `ON_SCOPE_EXIT` as a substitute for proper object ownership — it is a local convenience, not a lifecycle manager.
