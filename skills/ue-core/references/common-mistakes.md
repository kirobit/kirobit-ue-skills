# Common Mistakes — Extended Notes

Narrower scenarios pulled out of the main SKILL.md checklist. Two readers:

- **While authoring:** read an entry when its trigger condition actually applies, not on every edit.
- **While debugging:** `ue-debug` scans the **Symptom:** lines to turn a bug report into candidate hypotheses. Every entry carries one; add it when you add an entry.

## Deferred callback captured across a pooled actor

**Symptom:** a delayed effect (floating text, VFX, state change) lands on the wrong actor, or on one that was just reused from the pool — no crash, no log error.

**`TWeakObjectPtr` alone is not enough** for a deferred callback (timer/async-load) on an actor that comes from an object pool. If actors are recycled from a pool (never `Destroy()`'d, just reset and reused — check the owning subsystem for a "GetIdleFromPool"/`ApplyDefinition`-style reassignment pattern before assuming otherwise), a `TWeakObjectPtr` captured at the start of a multi-second `FTimerDelegate`/async-load callback stays valid even if the exact actor gets reused for a *different* logical instance before the callback fires — it will silently act on the wrong instance instead of crashing, which is why this is easy to miss in testing.

**Fix:** add a per-instance "generation"/"visit serial" `int32` bumped at the pool-reassignment point, capture it alongside the weak pointer, and re-check it inside the callback before acting — same idea as validating a `TWeakObjectPtr` against a currently-active-instance field before trusting a deferred call.

Caught via an architecture-review pass on a real production bug — a gameplay item's floating-text timer touching a pooled NPC actor (`ANPCActor`, pooled by `UNPCSpawnSubsystem`); fixed with `ANPCActor::GetInstanceSerial()` bumped in `ApplyDefinition()`.

## Forward-declared USTRUCT as a UFUNCTION() dynamic-delegate handler parameter

**Symptom:** UHT or compile errors in `.gen.cpp` about an incomplete type, or the dynamic delegate handler never fires even though `AddDynamic` ran.

The general rule "forward declare in headers when only a pointer/reference is needed" (see SKILL.md's coding standard) has an exception for `UFUNCTION()`-marked handlers of `DECLARE_DYNAMIC_MULTICAST_DELEGATE*` params: UHT needs the complete type of any `USTRUCT` parameter to generate that function's reflection metadata, even though the C++ signature itself only takes a `const&`. A bare `struct FSomeStruct;` forward declaration compiles as plain C++ but produces broken UHT-generated code for the `UFUNCTION()`.

**Trigger:** adding a new subsystem/class that binds `AddDynamic(this, &UMyClass::OnSomething)` to an existing dynamic multicast delegate carrying a `USTRUCT` param (e.g. `DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnThing, const FThingData&, Data)`), and declaring the handler as `UFUNCTION() void OnSomething(const FThingData& data);` in a header that only forward-declares `FThingData`.

**Fix:** `#include` the header where the struct is fully defined, instead of forward-declaring it. Don't guess — check how an *existing* listener of the same delegate declares its own handler header. If that file does a full include rather than a forward declare, that's the working pattern to copy (a forward-declare there would have already failed for them too).

Caught in a real production bug adding `UBillingSubsystem::OnRoundSummaryReady(const FRoundSummary& summary)` as a new `UStatsSubsystem::OnRoundSummaryReady` listener — a `struct FRoundSummary;` forward declaration looked correct by the general rule, but `UUIManagerSubsystem.h` (an existing listener of the same delegate) already did a full `#include "Systems/StatsSubsystem.h"` instead of forward-declaring, which was the tell. Fixed before ever attempting the build by matching that precedent.

## Edit tool flattens CRLF to LF

**Symptom:** `p4 diff -du` shows every line of a touched file as changed although only a few lines' content changed.

**Perforce projects only** — see SKILL.md's "Source Control — CRLF Resave Check"; skip entirely on git.

A Perforce depot on Windows is often CRLF, or mixed. The agent's Edit tool has been observed rewriting a touched file's line endings to LF, which shows up as every line changed in `p4 diff -du <file>` even though only a few lines' content actually changed.

**Check the diff on every file you touched before building** — if the whole file appears modified, the endings were flattened; resave with CRLF before the final build/CL. `check_code_style.py` reports line-ending state as WARN either way, so use `p4 diff -du` (not the checker) to catch this specific this-edit-caused-a-full-file-diff case.

**Prevent it:** edit CRLF or mixed files with `python <skills-dir>/ue-core/scripts/replace_keep_eol.py <file> <old> <new>` (`--old-file`/`--new-file` for multi-line text). It leaves every byte outside the match alone. Don't use Git Bash `sed -i` (it strips CRLF) or Python text-mode writes (on Windows they turn every LF into CRLF).

## Soft pointer declared but never loaded

**Symptom:** a mesh/class/asset set in the editor is null at runtime (`Get()` returns nullptr) — often works in PIE after the asset was opened, fails in a fresh editor session or packaged build.

**Trigger:** adding a `TSoftObjectPtr`/`TSoftClassPtr` member (e.g. swapping a hard `TObjectPtr`/`TSubclassOf` for a soft one per the Smart Pointers table) and reading it with `Get()`.

`Get()` only returns an asset that is already in memory — it never loads. With no `RequestAsyncLoad()`/`LoadSynchronous()` anywhere on the path, the pointer resolves to null at runtime even though the property is correctly set in the editor, and it can pass in PIE when something else happened to load the asset first.

**Fix:** apply SKILL.md's "Soft pointer load site" rule — name the load site in the same change and handle the not-yet-loaded case where it is resolved.

Caught in a real production bug: an implementing agent followed the "prefer soft references" advice, declared the soft pointer, never loaded it, and a developer had to debug the resulting null.

## Value derived from a soft asset cached before its async load finishes

**Symptom:** behavior is wrong only the first time after the editor/game starts (e.g. a multi-hit combo treated as single-hit), then correct on every later run once the asset is resident.

**Trigger:** caching something computed from a `TSoftObjectPtr` asset (a count, a length, a notify list) at setup time, when the asset's only load site is a `RequestAsyncLoad` that starts at or after that setup. The getter falls back to a default (`Get()` is null, so it returns 1/0/empty) and the default is cached.

**Fix:** preload the asset before the consumer can run (e.g. a fragment's `AppendPreloadPaths`), and re-derive the cached value at the first point the asset is guaranteed loaded (e.g. when its montage is actually playing). Seen in a minigame widget that cached a hit count from a montage that wasn't loaded yet.

## Raw UObject pointer member without UPROPERTY

**Symptom:** crash with a garbage/`0xDDDDDDDD`-style pointer or an access violation some seconds after the object was created, often after a level change or GC pass (`gc.CollectGarbageEveryFrame 1` makes it immediate).

**Trigger:** declaring a `UObject*` (or `TObjectPtr`) member in a `UCLASS`/`USTRUCT` without `UPROPERTY()`, or storing a `UObject*` in a plain C++ container that GC can't see.

The garbage collector only follows references it can see through reflection. An unmarked pointer doesn't keep its target alive and isn't nulled when the target is collected, so it dangles.

**Fix:** `UPROPERTY() TObjectPtr<>` for owning references; `TWeakObjectPtr<>` for non-owning ones, checked with `IsValid()` before use.

## AddDynamic in the constructor, or a delegate outliving its bound object

**Symptom:** a handler never fires in placed/spawned instances even though the binding code "ran"; or a crash/ensure inside a delegate broadcast after the listener was destroyed.

**Trigger:** calling `AddDynamic`/`AddUObject` in a constructor (it binds on the CDO and the binding isn't reliably carried to instances), or binding to a longer-lived object's delegate without removing the binding in `EndPlay`/`Deinitialize`.

**Fix:** bind in `BeginPlay` (actors), `NativeConstruct` (widgets), or `Initialize` (subsystems); unbind in the matching teardown. Prefer `AddUObject`/`AddWeakLambda` for native delegates so a dead listener is skipped rather than called.

## BeginPlay ordering assumptions

**Symptom:** a null or default value read in `BeginPlay` that is fine a frame later; behavior differs between placed-in-level and spawned actors, or between PIE and packaged.

**Trigger:** one actor's `BeginPlay` reading state another actor, component, GameMode, or subsystem sets in its own `BeginPlay`/`OnPossess`. Actor `BeginPlay` order across a level isn't guaranteed.

**Fix:** have the dependency announce readiness (a delegate or an explicit `Register` call from the dependency), or read lazily at first use. For components on the same actor, the owner can initialize them in order from its own `BeginPlay`.

## Editing the CDO instead of the instance

**Symptom:** a change applied at runtime affects every instance (or future spawns) instead of one; or an edit made "on the class" in C++ doesn't show on already-placed instances in the level.

**Trigger:** writing through `GetDefault<>()`/`GetMutableDefault<>()`/`StaticClass()->GetDefaultObject()` when an instance was meant; or changing a constructor default and expecting placed instances whose property was overridden in the editor to pick it up.

**Fix:** write to the instance. Treat the CDO as read-only at runtime. For level instances, check the per-instance override in the Details panel (the reset-to-default arrow) before assuming the C++ default applies.

## Timer outliving its owner

**Symptom:** a crash or an effect firing after the actor/widget was destroyed or the level changed; the callstack runs through `FTimerManager::Tick`.

**Trigger:** `SetTimer` with a lambda capturing raw `this` or other raw pointers, or a timer that `EndPlay` never clears.

**Fix:** use `FTimerDelegate::CreateUObject`/`CreateWeakLambda`, which are skipped once the object is gone, and call `GetWorldTimerManager().ClearAllTimersForObject(this)` in `EndPlay`. For pooled actors see "Deferred callback captured across a pooled actor" above.

## Stale Blueprint or Live Coding class

**Symptom:** a C++ change "doesn't take" — old behavior persists, a new `UPROPERTY` is missing from a Blueprint's Details panel, or Blueprint nodes show "REINST_"/"TRASHCLASS_" types.

**Trigger:** changing a header (new `UPROPERTY`/`UFUNCTION`, changed class layout) and relying on Live Coding, which only patches function bodies; or a Blueprint child compiled against the old parent layout.

**Fix:** close the editor and do a full build for any header change, then recompile and resave affected Blueprints. Live Coding is for `.cpp` function-body edits only.

## BindWidget name mismatch

**Symptom:** the widget Blueprint fails to compile with "A required widget binding ... was not found"; or, with `BindWidgetOptional`, the C++ pointer stays null and the widget silently does nothing.

**Trigger:** a `UPROPERTY(meta = (BindWidget))` member whose name doesn't exactly match the widget's name in the WBP hierarchy, or whose type doesn't match that widget's class.

**Fix:** make the WBP widget name and the C++ member name identical (case-sensitive) and the types compatible. Null-check `BindWidgetOptional` members before use.

## Widget on a pooled actor unbinds data in NativeDestruct

**Symptom:** a world-space widget on a pooled actor (`UWidgetComponent`) works for the first few spawns, then stays blank or stale for every reused actor; it "comes back" only when the pool grows. No error logged.

**Trigger:** a `UUserWidget` that binds gameplay delegates once (e.g. a `SetX(actor)` called from the owner's `BeginPlay`) but unbinds them in `NativeDestruct`. A widget component tears down the widget's Slate while its pooled owner is hidden/recycled and rebuilds it on reuse; the `UUserWidget` object survives, so the one-time bind never runs again.

**Fix:** tie data bindings to the UObject, not Slate: bind/unbind only where the data source is assigned or swapped. Dynamic delegates are weak, so a destroyed widget is never called. Keep `NativeDestruct` for Slate-scoped cleanup (timers, visibility flags) that the next activation re-arms. Diagnose by logging the delegate's listener count (`GetAllObjects().Num()`) at broadcast on first vs. reused visits.

## Styling or animation driven from widget C++

**Symptom:** a designer's colour, brush, font or animation change in the WBP has no effect at runtime, or gets overwritten the moment state changes; deleting or renaming a decorative element breaks the WBP compile.

**Trigger:** a `UUserWidget` subclass that calls `SetColorAndOpacity`/`SetBrush*`/`SetFont*`, holds `FLinearColor`/`FSlateBrush` `EditAnywhere` slots, `BindWidget`s decorative elements to restyle them, or plays a `BindWidgetAnim` animation itself.

**Fix:** move the decision to the view. C++ exposes semantic state (an enum, a bool, raw `Remaining`/`Total`) on the ViewModel; the WBP maps it to colours, brushes and animations through View Bindings and conversion functions. When gameplay must wait on an animation, the WBP calls a completion command when it finishes. The contract is in `ue-plan/references/widget-pipeline.md` section 3.

## Subsystem scope mismatch

**Symptom:** subsystem state resets on level travel (World subsystem where GameInstance was needed), or leaks across PIE sessions/levels (GameInstance subsystem holding per-level actors); `GetSubsystem` returns null from the wrong context.

**Trigger:** choosing `UWorldSubsystem` vs `UGameInstanceSubsystem` vs `ULocalPlayerSubsystem` without matching the lifetime of the state it holds.

**Fix:** pick the subsystem whose lifetime matches the data. A GameInstance subsystem that references world actors must drop them on world teardown (`FWorldDelegates::OnWorldCleanup`), and should hold them through `TWeakObjectPtr`.

## Property never replicates

**Symptom:** a value is correct on the server but stays at its default on clients; `OnRep_` never fires.

**Trigger:** a `UPROPERTY(Replicated)`/`ReplicatedUsing` member with no `DOREPLIFETIME` entry in `GetLifetimeReplicatedProps`, or an actor/component whose `bReplicates` (`SetIsReplicatedByDefault(true)` for components) is off.

**Fix:** add the `DOREPLIFETIME` line, make sure `GetLifetimeReplicatedProps` calls `Super`, and confirm the owning actor and component both replicate. Set the value on the server — client-side writes never replicate back.

## RPC called on an actor the client doesn't own

**Symptom:** a `Server` RPC called from a client silently does nothing (the log shows "No owning connection for actor ..." at `LogNet` Warning verbosity).

**Trigger:** calling a `UFUNCTION(Server, ...)` on an actor whose owner chain doesn't lead to the calling client's `PlayerController` — for example a door, pickup, or other world actor.

**Fix:** route the request through an actor the client owns (its `PlayerController`, `PlayerState`, or possessed `Pawn`), passing the target actor as a parameter; or set the target's owner on the server when that is the intended design.

## Hiding a world-space UWidgetComponent tears its widget down

**Symptom:** after `UWidgetComponent::SetVisibility(false)` and back to `true`, the widget draws again, but state it reports from `NativeDestruct`/`NativeConstruct` is wrong. In one real case a world-space display reported itself hidden, so a HUD timer gated on it never came back.

**Trigger:** toggling the component's visibility to hide a `UUserWidget` that does work in `NativeDestruct` (unbinding, "I am hidden" notifications) and expects that to mean end of life.

**Fix:** to hide temporarily, collapse the widget itself (`UUserWidget::SetVisibility(ESlateVisibility::Collapsed)`, restoring the class default) and leave the component visible. Use `NativeDestruct` only for real teardown work.
