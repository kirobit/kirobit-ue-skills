# Algo Namespace

`Algo::` provides a collection of algorithms for UE containers, similar to `<algorithm>` in the C++ standard library.

Header: `#include "Algo/MaxElement.h"` etc. — or include `CoreMinimal.h` which pulls them transitively.

## Common Algorithms

```cpp
// Max element
float* Highest = Algo::MaxElement(Floats);
const Foo* HighestByX = Algo::MaxElementBy(FooArray, [](const Foo& F) { return F.X; });

// Binary search (requires sorted array)
int32 Index = Algo::BinarySearch(Values, TargetValue);
int32 Lower = Algo::LowerBound(Values, TargetValue);  // first position ≥ target
int32 Upper = Algo::UpperBound(Values, TargetValue);  // first position > target

// Accumulate
const float Sum = Algo::Accumulate(Values, 0.0f);

// Sort and shuffle
Algo::HeapSort(Values);
Algo::RandomShuffle(Values);
Algo::Reverse(Values);
Algo::Rotate(Values, RotateOffset);

// Counting
int32 Count = Algo::Count(Values, Target);
int32 CountIf = Algo::CountIf(Values, [](int32 V) { return V > 0; });

// Transform
Algo::Transform(Source, Dest, [](int32 V) { return V * 2; });
```

**Notes:**
- Many algorithms return indices or pointers to elements; check for null/`INDEX_NONE` before use.
- `BinarySearch` requires the array to be sorted first; use `Sort()` or `HeapSort()` first.
- `MaxElement` returns a pointer — null if the array is empty.
