# affected-checks-for-unity

[English](README.md) · [한국어](README.ko.md) · **简体中文** · [日本語](README.ja.md)

只运行改动会影响到的 Unity 测试：沿着脚本、场景、预制体和数据文件查找。

```
$ affected-checks run
1 changed, 1 of 3 test classes picked
  DoorPlayTests: Assets/Play/DoorPlayTests.cs <- Assets/Code/Door.cs
PlayMode: running
PlayMode: ok, 1 passed
```

- **精确到测试类。** 只运行与改动有关的测试类，而不是整个程序集。
- **数据也算。** 修改 `StreamingAssets` 里的 JSON 文件、预制体或场景，会运行读取它们的测试。
- **说明原因。** 每个选中的测试类都会列出从测试到改动文件的路径。
- **拿不准就全部运行。** 改动了包、项目设置、程序集定义，或删除了文件，就会选中所有测试。
- **坏掉的项目算失败。** 脚本编译不过、没有测试结果、一个测试都没运行，都会判为失败并说明原因。

## 安装

需要 Python 3.11 或更高版本以及 git。不会往 Unity 项目里添加任何东西。

```
pip install affected-checks-for-unity
```

## 使用

先在编辑器中关闭项目，然后在 Unity 项目文件夹里运行：

```
affected-checks list                         # 未提交的改动会影响哪些测试，以及原因
affected-checks run                          # 运行这些测试
affected-checks run --since origin/main      # 本分支离开 main 之后的所有改动
affected-checks run --all                    # 所有测试
affected-checks run --compare                # 运行所有测试，并列出会被漏掉的
affected-checks run -- -nographics           # -- 之后的内容会传给 Unity
```

编辑器依次从 `--unity`、环境变量 `UNITY_EDITOR`、Unity Hub 的默认文件夹中查找。结果和日志保存在
`affected-checks-results/`，请把它加入 `.gitignore`。只有全部通过时，退出码才是 0。

### 在 CI 中

请拉取完整历史，这样才能把分支与 main 比较：

```yaml
- uses: actions/checkout@v5
  with:
    fetch-depth: 0
- run: pip install affected-checks-for-unity
- run: affected-checks run --since origin/${{ github.base_ref }}
```

运行器上需要已激活许可证的 Unity。如果由其他工具启动 Unity，`affected-checks list --json` 会为每种测试模式输出
`filter`，把它传给 `-testFilter` 即可：`null` 表示不用运行，空字符串表示全部运行。

## 如何选择

它只读取文件，不会启动 Unity。

| 从 | 到 |
|---|---|
| 脚本 | 声明了它所用名称的脚本，以及这些类的派生类 |
| 场景、预制体等资源 | 它通过 GUID 指向的内容，包括脚本 |
| 字符串中含有 `"Assets/…"` 的脚本 | 该路径下的文件 |
| 使用 `StreamingAssets`、`Resources`、`AssetDatabase`、Addressables 或加载场景的脚本 | 所有可能以这种方式加载的文件 |

名称按单词匹配，所以有时会多选一些。

## 会漏掉什么

- `Assets`、`Packages`、`ProjectSettings` 之外的文件会被忽略，除非项目使用了 `file:` 包。
- 脚本用其他方式拼出路径来读取的 `Assets` 内数据文件，例如路径写在另一个文件里。
- 着色器 `#include` 的文件。

请不时用 `--compare` 运行一遍，例如每晚一次。它会运行所有测试，然后列出平时会被跳过、但这次失败的测试。

已在 Windows 上的 Unity 6.3 中试过 EditMode 和 PlayMode，尚未在 macOS 或 Linux 的 Unity 编辑器上试过。

## 与 Unity 官方命令的区别

Unity 官方的命令行工具也有 `unity test --affected`。它会跳过代码改动影响不到的测试程序集，并且需要先有一次完整运行的
结果文件。我们用 1.3.0 版试用时，只要改动了数据文件或测试脚本，或者改动影响到 PlayMode 测试，它就会运行所有测试。如果这样
就够用，请使用它：它是官方工具，拿不准时会多运行一些，更稳妥。

## 许可证

MIT

affected-checks-for-unity 未获得 Unity Technologies 或其关联公司的赞助，也与其没有关联。“Unity”是 Unity Technologies 或其
关联公司在美国及其他国家或地区的商标或注册商标。
