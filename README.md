# affected-checks-for-unity

**English** · [한국어](https://github.com/remnantlab/affected-checks-for-unity/blob/main/README.ko.md) · [简体中文](https://github.com/remnantlab/affected-checks-for-unity/blob/main/README.zh-CN.md) · [日本語](https://github.com/remnantlab/affected-checks-for-unity/blob/main/README.ja.md)

Run only the Unity tests a change can reach: through scripts, scenes, prefabs and data files.

```
$ affected-checks run
1 changed, 1 of 3 test classes picked
  DoorPlayTests: Assets/Play/DoorPlayTests.cs <- Assets/Code/Door.cs
PlayMode: running
PlayMode: ok, 1 passed
```

- **Down to the test class.** A change runs the test classes that reach it, not the whole assembly.
- **Data counts.** Editing a JSON file in `StreamingAssets`, a prefab or a scene runs the tests that read it.
- **It says why.** Each picked class comes with the chain of files from the test to the change.
- **When unsure, it runs everything.** A changed package, project setting, assembly definition or deleted file picks
  every test.
- **A broken project fails.** A script that does not compile, a missing result or zero tests run is a failure, with the
  reason.

## Install

Python 3.11 or newer and git. Nothing is added to the Unity project.

```
pip install affected-checks-for-unity
```

## Use

In the Unity project's folder, with the project closed in the editor:

```
affected-checks list                         # what uncommitted work reaches, and why
affected-checks run                          # run it
affected-checks run --since origin/main      # everything since this branch left main
affected-checks run --all                    # every test
affected-checks run --compare                # every test, then what would have been missed
affected-checks run -- -nographics           # what follows -- goes to Unity
```

The editor comes from `--unity`, then the `UNITY_EDITOR` variable, then Unity Hub's usual folder. Results and logs go to
`affected-checks-results/`; add it to `.gitignore`. The exit code is 0 only when everything passed.

### In CI

Fetch the whole history, so the branch can be compared with main:

```yaml
- uses: actions/checkout@v5
  with:
    fetch-depth: 0
- run: pip install affected-checks-for-unity
- run: affected-checks run --since origin/${{ github.base_ref }}
```

The runner needs an activated Unity. If something else starts Unity for you, `affected-checks list --json` prints a
`filter` for each test mode to pass as `-testFilter`: `null` means run nothing, an empty string means run every test.

## How it picks

It reads the files; it does not start Unity.

| From | To |
|---|---|
| a script | scripts that declare a name it uses, and classes derived from them |
| a scene, prefab or other asset | what it points to by GUID, scripts included |
| a script with `"Assets/…"` in a string | the files under that path |
| a script that uses `StreamingAssets`, `Resources`, `AssetDatabase`, Addressables or scene loading | every file that could be loaded that way |

Names are matched as words, so it sometimes picks too much.

## What it misses

- Files outside `Assets`, `Packages` and `ProjectSettings` are ignored, except when the project uses a `file:` package.
- A data file in `Assets` that a script finds by a path put together some other way, such as one stored in another file.
- Files a shader `#include`s.

Run `--compare` now and then, such as every night. It runs every test, then lists the failed ones a normal run would have
skipped.

Tried with Unity 6.3 on Windows, EditMode and PlayMode. Not yet tried with the Unity editor on macOS or Linux.

## Next to Unity's own command

Unity's command-line tool has `unity test --affected`. It skips test assemblies a code change does not reach, and it
needs the report of an earlier full run. In our trial of version 1.3.0 it ran every test when a data file or a test
script changed, and when a change reached PlayMode tests. If that is fine enough, use it: it is official and errs on
the side of running more.

## License

MIT

affected-checks-for-unity is not sponsored by or affiliated with Unity Technologies or its affiliates. "Unity" is a
trademark or registered trademark of Unity Technologies or its affiliates in the U.S. and elsewhere.
