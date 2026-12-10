# Data Flow Documentation Template

Use these templates to document how data flows between UE subsystems in your project. Replace the example content with your actual systems.

---

## Sequence Diagram Template

Use sequence diagrams for **temporal flows** — showing the order of operations between actors and subsystems.

```mermaid
sequenceDiagram
    participant Player as APlayerCharacter
    participant Inventory as UInventoryComponent
    participant Crafting as UCraftingSubsystem
    participant Recipe as UCraftingRecipeData
    
    Note over Player: Player initiates crafting
    Player->>Inventory: GetAvailableItems()
    Inventory-->>Crafting: ItemList
    
    Crafting->>Recipe: CheckRequirements(ItemList)
    Recipe-->>Crafting: RequirementsMet(true)
    
    Crafting->>Inventory: ConsumeItems(Ingredients)
    Crafting->>Inventory: AddItem(CraftedOutput)
    Crafting-->>Player: OnCraftingComplete(ResultItem)
```

## Data Flow Diagram Template

Use flow diagrams for **structural flows** — showing how data moves through system layers.

```mermaid
graph TD
    subgraph "Configuration Layer (DataAssets)"
        ItemDefs["UItemDefinition[]"]
        RecipeDefs["UCraftingRecipe[]"]
        LootTables["ULootTable[]"]
    end

    subgraph "Subsystem Layer (Runtime State)"
        InventorySub["UInventorySubsystem<br/><i>WorldSubsystem</i>"]
        CraftingSub["UCraftingSubsystem<br/><i>WorldSubsystem</i>"]
        QuestSub["UQuestSubsystem<br/><i>GameInstanceSubsystem</i>"]
    end

    subgraph "Actor Layer"
        PlayerChar["APlayerCharacter"]
        Chest["ALootChest"]
        Vendor["AVendorNPC"]
    end

    ItemDefs --> InventorySub
    RecipeDefs --> CraftingSub
    LootTables --> Chest
    
    InventorySub --> PlayerChar
    CraftingSub --> InventorySub
    QuestSub --> InventorySub
```

## Subsystem Ownership Diagram Template

Use ownership diagrams to show **which subsystem owns which actors/components**.

```mermaid
graph TB
    subgraph "UGameInstance Scope"
        SaveSub["USaveSubsystem<br/><i>UGameInstanceSubsystem</i>"]
        AudioSub["UAudioSubsystem<br/><i>UGameInstanceSubsystem</i>"]
    end

    subgraph "UWorld Scope"
        CombatSub["UCombatSubsystem<br/><i>UWorldSubsystem</i>"]
        SpawnSub["USpawnSubsystem<br/><i>UWorldSubsystem</i>"]
        WeatherSub["UWeatherSubsystem<br/><i>UWorldSubsystem</i>"]
    end

    subgraph "Actor Layer"
        Player["APlayerCharacter"]
        Enemy["AEnemyCharacter"]
        Pickup["APickupActor"]
    end

    CombatSub --> Player
    CombatSub --> Enemy
    SpawnSub --> Enemy
    SpawnSub --> Pickup
    SaveSub --> CombatSub
    SaveSub --> SpawnSub
```

## System Context Diagram Template (C4)

Use C4 context diagrams for **high-level system boundaries**.

```mermaid
C4Context
    title Project Name — System Context

    Person(player, "Player", "Human player controlling the game character")
    
    System_Boundary(game, "Game Systems") {
        System(combat, "Combat System", "Damage, weapons, abilities")
        System(inventory, "Inventory System", "Item storage, equipment, crafting")
        System(progression, "Progression System", "XP, levels, skill trees")
    }

    Rel(player, combat, "Engages in combat encounters")
    Rel(player, inventory, "Manages items and equipment")
    Rel(combat, progression, "Awards XP on kills")
    Rel(inventory, combat, "Provides equipped weapon stats")
```

---

## Usage

1. Copy the relevant template sections into your `Design/Data_Flows.md`
2. Replace example subsystems, actors, and components with your project's actual systems
3. Maintain these diagrams alongside your code — update when architecture changes
4. Use as input for the Output Template's Data Flow section (see SKILL.md Part 2)
