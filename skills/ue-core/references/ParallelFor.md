# ParallelFor

`ParallelFor` distributes loop iterations across multiple threads. Use it for heavy per-element computation where shared state is minimized.

Header: `#include "Async/ParallelFor.h"` (or pulled via `CoreMinimal.h`).

## Basic Pattern

```cpp
TArray<FVector> AllLocations;
TQueue<FVector, EQueueMode::Mpsc> ValidLocations; // MPSC = multi-producer, single-consumer

ParallelFor(AllLocations.Num(), [&ValidLocations, &AllLocations](int32 Index)
{
    const FVector& Location = AllLocations[Index];
    // expensive work per element
    ValidLocations.Enqueue(Location);
});
```

## With Flags

```cpp
// EParallelForFlags::ForceSingleThread — useful for debugging
// EParallelForFlags::Unbalanced — skip work-stealing overhead for very fast tasks
ParallelFor(Num, Lambda, EParallelForFlags::Unbalanced);
```

## Thread Safety Rules

- **Never** write to a non-thread-safe container from multiple threads (e.g., `TArray::Add` from parallel iterations)
- **Use `TQueue<T, EQueueMode::Mpsc>`** to collect results from parallel threads
- **Read-only access** to shared data is safe if nothing else is writing
- **Atomics** (`FThreadSafeCounter`, `TAtomic<T>`) for shared counters

## When to Use

- Per-element work is computationally heavy (path checks, ray tests, distance calculations)
- The loop body is mostly independent across iterations
- The array has many elements (typically >100+)

## When NOT to Use

- Cheap loops — thread setup overhead outweighs benefit
- Loops that write to shared non-atomic state
- Loops that call UObject APIs (most UObject functions are game-thread only)
- Loops that call `GetWorld()`, `Spawn`, `Destroy`, or any actor/component mutation
