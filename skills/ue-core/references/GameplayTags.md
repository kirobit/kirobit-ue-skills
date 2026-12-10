# Gameplay Tag Filters

Use the `Categories` meta on `FGameplayTag` to filter the tag picker in the editor. This limits the dropdown to the specified root tag and its children.

```cpp
UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Demo", meta=(Categories="GameplayEvent"))
FGameplayTag ExampleTag;
```

The same filter works for function parameters:

```cpp
UFUNCTION(BlueprintCallable)
void Func(UPARAM(meta = (Categories="GameplayEvent")) FGameplayTag Tag);
```

**Notes:**
- The tag picker only displays `GameplayEvent` and its child tags.
- Leaving `Categories` empty shows all registered tags.
- Module: `GameplayTags` (add to Build.cs `PublicDependencyModuleNames`)
- Header: `#include "GameplayTagContainer.h"`
