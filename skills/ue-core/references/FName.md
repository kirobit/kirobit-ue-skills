# FName GetOptions Filter

Use `UPARAM(meta = (GetOptions=...))` to provide a dynamic dropdown list for `FName` parameters. This behaves similarly to an enum picker, but values can be built at runtime.

```cpp
UFUNCTION(BlueprintCallable)
void Bar(UPARAM(meta = (GetOptions = BarParams)) FName Param);

UFUNCTION()
static TArray<FName> BarParams();

TArray<FName> Foo::BarParams()
{
    static const TArray<FName> Names =
    {
        FName(TEXT("Pawn")),
        FName(TEXT("Rigidbody"))
    };
    return Names;
}
```

Also works on UPROPERTY:

```cpp
UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Demo", meta=(GetOptions=BarParams))
FName BarProperty;
```

**Notes:**
- `BarParams` does not need to be `static`, but a static list avoids repeated allocation.
- The dropdown is populated dynamically each time the editor queries options.
- `FName` comparison is O(1) (integer comparison) — prefer over FString for identifiers.
