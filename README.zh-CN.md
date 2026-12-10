<div align="center">
  <h1>kirobit-ue-skills</h1>
  <p><b>让你的 AI 编程助手学会编译、测试和调试 Unreal Engine 5 C++。</b></p>
  <p>
    <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT license">
    <img src="https://img.shields.io/badge/Unreal%20Engine-5.8-313131?style=flat-square&logo=unrealengine" alt="Unreal Engine 5.8">
    <img src="https://img.shields.io/badge/agents-Claude%20Code%20%7C%20Codex%20%7C%20Cursor%20%7C%20Gemini%20CLI-6f42c1?style=flat-square" alt="Agents: Claude Code, Codex, Cursor, Gemini CLI">
  </p>
  <p>
    <a href="#安装">安装</a> ·
    <a href="#如何使用">使用</a> ·
    <a href="#反馈">反馈</a> ·
    <a href="https://x.com/kirobitely">X</a>
  </p>
  <p><a href="README.md">English</a> · 简体中文</p>
</div>

面向 Unreal Engine 5 C++ 的 AI 编程助手技能包（Agent Skills）。装上之后，你的编程助手会在每次修改后编译项目、运行 CQTest 测试、用日志和测试定位运行时 Bug，写出第一次编译就能通过的 Unreal C++ 代码。

这些技能是我在开发一款 Unreal Engine 5 游戏时写的，每天都在用。支持 Claude Code、Codex、Gemini CLI、Cursor，以及其他能读取 `SKILL.md` 技能的 AI 助手。

技能文件本身是英文的。AI 助手可以直接读懂，并且会用你提问时的语言回答你。

## 为什么需要这些技能

AI 编程助手在 Unreal 里总是犯同样的四个错误：

1. **不编译。** 助手改完 C++ 就说“完成了”。`ue-ci` 会在每次 C++ 修改后自动编译；编辑器开着的时候，它会改用 Live Coding。
2. **不测试。** CQTest 的文档很少。`ue-test` 负责编写 CQTest 测试、以无界面（headless）方式运行，并读取测试结果。测试运行器在没有失败时也可能返回异常的退出码，它也能正确处理。
3. **靠猜修 Bug。** `ue-debug` 会追踪对象的生命周期，并给可能的原因排序。它用带标签的日志或一个失败的测试证实其中一个原因，最后清理掉自己加的日志。
4. **写出看起来对、实际上错的 Unreal C++。** 常见的例子：软指针从来没有加载；裸 `UObject*` 成员没有加 `UPROPERTY`；`check()` 在 Shipping 构建里被编译掉。`ue-core` 和 `ue-architecture` 会在助手写代码之前拦住这些问题，`check_code_style.py` 会在写完之后再检查一遍。

## 能拦住什么

### 能通过 PIE 测试的 Bug

让 AI 助手写一个武器拾取物，它会照着“优先使用软引用”的常见建议，写出这样的代码：

```cpp
// WeaponPickup.h
UPROPERTY(EditDefaultsOnly)
TSoftObjectPtr<UStaticMesh> PickupMesh;

// WeaponPickup.cpp
void AWeaponPickup::BeginPlay()
{
	Super::BeginPlay();
	MeshComponent->SetStaticMesh(PickupMesh.Get());
}
```

它能编译通过；只要你在编辑器里打开过这个网格体，PIE 里也一切正常。但在新开的编辑器会话或打包版本里，拾取物没有网格体。`Get()` 只会返回已经在内存里的资源，而这个资源从来没有被加载过。

`ue-core` 会对助手改动的每个文件运行 `check_code_style.py`，检查器会报告这个问题：

```text
WeaponPickup.h:25: WARN: soft pointer 'PickupMesh' has no load site in WeaponPickup.cpp -- Get() never loads, so it stays null at runtime; add RequestAsyncLoad (or LoadSynchronous with a comment saying why a hitch is fine), unless another class loads it
```

接着助手按照 `ue-core` 的“加载点”规则修复：异步加载资源、保存句柄、用弱指针捕获 `this`，并在网格体没有设置时大声报错：

```cpp
void AWeaponPickup::BeginPlay()
{
	Super::BeginPlay();

	if (!ensureAlwaysMsgf(!PickupMesh.IsNull(), TEXT("PickupMesh is not set on %s"), *GetName()))
	{
		return;
	}

	TWeakObjectPtr<AWeaponPickup> WeakThis(this);
	MeshLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		PickupMesh.ToSoftObjectPath(),
		[WeakThis]()
		{
			if (WeakThis.IsValid())
			{
				WeakThis->MeshComponent->SetStaticMesh(WeakThis->PickupMesh.Get());
			}
		});
}
```

修复后的版本能通过检查。之后 `ue-ci` 编译项目，`ue-test` 运行测试。

### 更多能通过 PIE 的 Bug

下面两个问题脚本发现不了。`ue-core` 会在助手写代码之前，先把规则教给它。

| Bug | 你会看到什么 | 助手遵循的规则 |
|---|---|---|
| 定时器或异步加载的回调持有一个来自对象池的 Actor 的 `TWeakObjectPtr`，而回调触发之前，对象池已经复用了这个 Actor。 | 不崩溃，也没有日志。效果落在了错误的 Actor 上。 | 和弱指针一起捕获一个代数编号（generation），在回调里检查它是否仍然一致。 |
| `SetTimer` 的 lambda 捕获了裸 `this`。 | 正常游玩没问题。切换关卡后崩溃，调用栈里有 `FTimerManager::Tick`。 | 使用 `CreateWeakLambda` 或 `CreateUObject`，并在 `EndPlay` 里调用 `ClearAllTimersForObject(this)`。 |

## ue-core 教给助手什么

检查器负责机械性的规则。`ue-core` 的大部分内容，是助手在写 Unreal C++ 之前要读的知识：

- **大声失败的校验。** 根据失败的性质选择宏：程序员错误用 `ensureAlwaysMsgf`，可恢复的错误用 `ensure`，表达式有副作用时用 `verify`，错误的输入用带日志的 `if`。悄悄 `return` 会把 Bug 藏起来，而 `check()` 在 Shipping 里会消失。
- **该用哪种指针。** 一张表讲清 `TObjectPtr`、`TWeakObjectPtr`、`TSoftObjectPtr`、`TSoftClassPtr`、`TSubclassOf` 和 `TSharedPtr` 的用法，外加一条规则：每个软指针都必须有加载点。
- **18 个在真实项目里遇到的 Bug。** 每一条都写明症状、触发条件和修复方法。包括在构造函数里绑定委托、多个 Actor 之间的 `BeginPlay` 顺序、改了类默认对象（CDO）而不是实例、属性从不复制、在客户端不拥有的 Actor 上调用 RPC、`BindWidget` 名称不匹配，以及生命周期选错的子系统。
- **每个新类都要过的架构关卡。** 在助手写下第一行代码之前检查四件事：类的类型、这个类是否浅到没有存在的必要、模块边界，以及 GAS 和角色移动组件的约束。结果是 PASS、WARN 或 BLOCK。
- **按需查阅的参考资料。** 涵盖 `UPROPERTY` 和 `UFUNCTION` 说明符、委托、容器、`Algo`、`ParallelFor`、`ON_SCOPE_EXIT`、Gameplay Tag 筛选和 `FName` 下拉列表。

`check_code_style.py` 负责脚本能检查的规则，包括：每个 `if` 都要加花括号、`UObject*` 成员要加 `UPROPERTY`、不能对 `UObject` 使用 `TSharedPtr`、使用 `GENERATED_BODY()` 而不是旧宏、`.generated.h` 必须是最后一个 include、`.cpp` 的第一个 include 必须是自己的头文件、私有成员不能用 `BlueprintReadWrite`、嵌套过深、CQTest 保护宏、`check()`，以及没有加载点的软指针。

## 环境要求

- Windows
- Python 3
- 一个 Unreal Engine 5 C++ 项目。我在 Unreal Engine 5.8 上测试这些技能。

## 安装

Claude Code：

```bash
/plugin marketplace add kirobit/kirobit-ue-skills
/plugin install kirobit-ue-skills@kirobit-ue-skills
```

Codex、Gemini CLI、Cursor 和其他助手：

```bash
npx skills@latest add kirobit/kirobit-ue-skills
```

也可以手动安装：把 `skills/` 里的文件夹复制到助手的技能目录，例如 `<project>/.claude/skills/` 或 `<project>/.agents/skills/`。

## 第一次运行

编译相关的配置不需要你手动填写。第一次编译时，`ue-ci` 会找到你的引擎、`.uproject` 文件和编译目标，并把它们写进项目 `AGENTS.md` 里的 `## UE Build Cache` 区块。如果项目没有 `AGENTS.md`，就写进 `CLAUDE.md`：

```ini
build_tool=<EngineRoot>\Engine\Build\BatchFiles\Build.bat
engine_path=<EngineRoot>
uproject=<ProjectRoot>\MyGame.uproject
default_target=MyGameEditor
last_configuration=Development
run_tests=true
```

如果不想在每次编译后自动跑测试，把 `run_tests` 设为 `false`。

### 配置一次 CQTest

测试需要你的游戏模块依赖 CQTest 模块。安装版引擎没有 CQTest 的 Shipping 和 Test 二进制文件，所以只在其他构建配置里链接它。把下面的代码加进 `<YourGame>.Build.cs`，并把 `MYGAME` 改成你的模块名：

```csharp
bool bWithCQTest = Target.Configuration != UnrealTargetConfiguration.Shipping && Target.Configuration != UnrealTargetConfiguration.Test;
if (bWithCQTest)
{
    PrivateDependencyModuleNames.Add("CQTest");
}
PrivateDefinitions.Add("MYGAME_WITH_CQTEST=" + (bWithCQTest ? "1" : "0"));
```

`ue-test` 会用 `#if MYGAME_WITH_CQTEST` 包住每个测试文件。加上这个宏之后，如果有测试文件没有用它包住就直接包含 CQTest，`check_code_style.py` 会报错。

### 连接 unreal-api MCP 服务器

这一步是可选的。连接 [unreal-api MCP 服务器](https://github.com/codeturion/unreal-api-mcp) 之后，`ue-core` 会去查询 Unreal 函数签名和 `#include` 路径，而不是靠猜。

## 如何使用

直接用自然语言告诉助手你想做什么，不需要指定技能。例如：

```text
给玩家角色加一个体力组件。冲刺时消耗体力，走路两秒后开始恢复。
```

助手会按这个顺序加载技能：

```mermaid
flowchart LR
  A[ue-architecture: 代码放在哪里] --> B[ue-core: C++ 规则和风格检查]
  B --> C[ue-ci: 编译]
  C --> D[ue-test: 运行 CQTest]
  E[ue-debug: 报告 Bug] --> B
```

| 技能 | 什么时候启动 | 做什么 |
|---|---|---|
| [`ue-architecture`](skills/ue-architecture/SKILL.md) | 助手设计新的类或系统之前，自动启动。 | 决定功能放在哪里：组件、子系统、Actor 还是 GAS，以及哪些数据归谁管。 |
| [`ue-core`](skills/ue-core/SKILL.md) | 修改任何 `.h` 或 `.cpp` 之前，自动启动。 | 提供 Unreal C++ 规则，在新类写出来之前先检查设计，并对改动的文件运行 `check_code_style.py`。 |
| [`ue-ci`](skills/ue-ci/SKILL.md) | 任何 C++ 修改之后，自动启动。 | 编译项目；编辑器开着时使用 Live Coding。之后启动 `ue-test`。 |
| [`ue-test`](skills/ue-test/SKILL.md) | `ue-ci` 编译成功后，或者你要求写测试时。 | 编写并运行 CQTest 测试：`TEST`、`TEST_CLASS`、Actor 生成器和潜在动作（latent action）。 |
| [`ue-debug`](skills/ue-debug/SKILL.md) | 你报告崩溃或行为错误时，或者直接点名调用时。 | 通过生命周期追踪、原因排序、带标签日志复现、修复和清理来定位 Bug。 |

在 Claude Code 里点名调用技能，输入 `/kirobit-ue-skills:ue-debug`。在其他助手里，输入 `/ue-debug` 或直接说出技能名。

### 按任务开关测试

`ue-ci` 会在你给它的任务里找 `Tests:` 这一行，比如 issue、计划或者你的提示词：

- `Tests: required` 表示编译后运行测试。
- `Tests: skip` 表示跳过测试。

没有 `Tests:` 这一行时，`ue-ci` 按编译缓存里的 `run_tests` 来决定。

## 设计选择

- **使用 Epic 的命名规范。** AI 是从使用这套规范的代码里学会 Unreal 的。如果用自己的风格，助手还是会写回 Epic 的命名，你只能手动改。如果你的项目有自己的规范，`ue-core` 会跟随周围代码的写法。
- **注释只写为什么，不写做了什么。** 为某个临时方案辩护的注释会过时。下一个助手读到它，会以为可以继续保留这个临时方案。
- **只写模型还不知道的内容。** 技能里没有 `TArray` 和 `TMap` 的对比表。`ue-core` 只保留模型仍然会犯的错误，例如在 Shipping 里依赖 `check()`、从不加载软指针、以为 Shipping 构建里有 CQTest。
- **机械性的规则交给脚本检查。** `check_code_style.py` 的每条结果都写明规则和原因，这样助手修的是根本原因，而不是表面症状。

## Perforce 和 git

两者都支持。在 Perforce 下，`ue-core` 还会阻止助手把 CRLF 换行符改成 LF。否则 `p4 diff` 里每一行都会显示为已修改。它附带了 `replace_keep_eol.py`，修改文件时不会改动换行符。

## 下一步计划

第二批技能会加入规划、实现和审查：先 `ue-plan`，再 `ue-implement`，最后 `ue-review`。同时还会加入 `ue-module-map`：它为每个系统维护一张架构卡片，助手读卡片就行，不用再拿 grep 搜遍你的代码。只要装上第二批技能，现有的技能就会自动调用它们。

在 X 上关注进展：[@kirobitely](https://x.com/kirobitely)

## 反馈

欢迎在你自己的项目里试用，然后告诉我结果。每一份报告都能让我发现技能还没覆盖到的错误。

- [报告 Bug](https://github.com/kirobit/kirobit-ue-skills/issues/new?template=bug_report.yml)：技能做错了事，或者脚本运行失败。
- [提交技能反馈](https://github.com/kirobit/kirobit-ue-skills/issues/new?template=skill_feedback.yml)：助手仍然会犯的错误，或者应该增加、删除的规则。
- [发起讨论](https://github.com/kirobit/kirobit-ue-skills/discussions)：提问，或者分享你做的东西。

Issue 和讨论用中文写也可以。

想修改某个技能，请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。这些技能是从我自己的项目导出的，所以修改需要先通过 issue 提出。

## 致谢

- [Matt Pocock](https://github.com/mattpocock/skills)：他在使用 AI 编程助手方面的知识和经验，影响了我如何让 AI 产出更好的结果。
- Lauren Tan 的演讲 “All Code Is Slop”：“注释只写为什么，不写做了什么”这条规则来自这里。

## 许可证

MIT
