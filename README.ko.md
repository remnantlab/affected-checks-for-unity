# affected-checks-for-unity

[English](README.md) · **한국어** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

바꾼 곳이 닿는 Unity 테스트만 돌립니다. 스크립트, 장면, 프리팹, 데이터 파일을 모두 따라갑니다.

```
$ affected-checks run
1 changed, 1 of 3 test classes picked
  DoorPlayTests: Assets/Play/DoorPlayTests.cs <- Assets/Code/Door.cs
PlayMode: running
PlayMode: ok, 1 passed
```

- **테스트 클래스 단위로 고릅니다.** 어셈블리 전체가 아니라 바꾼 곳에 닿는 테스트 클래스만 돌립니다.
- **데이터도 봅니다.** `StreamingAssets`의 JSON 파일, 프리팹, 장면을 고치면 그것을 읽는 테스트를 돌립니다.
- **이유를 보여 줍니다.** 고른 클래스마다 테스트에서 바꾼 파일까지 이어지는 경로를 함께 적습니다.
- **확실하지 않으면 전부 돌립니다.** 패키지, 프로젝트 설정, 어셈블리 정의를 바꾸거나 파일을 지우면 모든 테스트를
  고릅니다.
- **망가진 프로젝트는 실패로 처리합니다.** 컴파일되지 않는 스크립트가 있거나, 결과가 없거나, 테스트가 하나도 돌지
  않으면 이유와 함께 실패로 알립니다.

## 설치

Python 3.11 이상과 git이 필요합니다. Unity 프로젝트에는 아무것도 추가하지 않습니다.

```
pip install affected-checks-for-unity
```

## 사용법

에디터에서 프로젝트를 닫고 Unity 프로젝트 폴더에서 실행합니다.

```
affected-checks list                         # 커밋하지 않은 변경이 닿는 테스트와 그 이유
affected-checks run                          # 그 테스트를 돌리기
affected-checks run --since origin/main      # 이 브랜치가 main에서 갈라진 뒤의 모든 변경
affected-checks run --all                    # 모든 테스트
affected-checks run --compare                # 모든 테스트를 돌리고 놓쳤을 테스트 확인
affected-checks run -- -nographics           # -- 뒤의 내용은 Unity에 그대로 전달
```

에디터는 `--unity`, `UNITY_EDITOR` 환경 변수, Unity Hub의 기본 폴더 순서로 찾습니다. 결과와 로그는
`affected-checks-results/`에 저장되므로 `.gitignore`에 추가해 주세요. 종료 코드는 모두 통과했을 때만 0입니다.

### CI에서

브랜치를 main과 비교할 수 있도록 전체 기록을 받아 옵니다.

```yaml
- uses: actions/checkout@v5
  with:
    fetch-depth: 0
- run: pip install affected-checks-for-unity
- run: affected-checks run --since origin/${{ github.base_ref }}
```

러너에 라이선스가 활성화된 Unity가 있어야 합니다. Unity를 다른 도구로 실행한다면 `affected-checks list --json`이
테스트 모드마다 출력하는 `filter` 값을 `-testFilter`에 넘기면 됩니다. `null`은 돌릴 테스트가 없다는 뜻이고, 빈
문자열은 모두 돌리라는 뜻입니다.

## 고르는 방법

파일만 읽으며 Unity를 실행하지 않습니다.

| 출발 | 도착 |
|---|---|
| 스크립트 | 그 스크립트가 쓰는 이름을 선언한 스크립트와 그 파생 클래스 |
| 장면, 프리팹 등의 에셋 | 스크립트를 포함해 GUID로 가리키는 것 |
| 문자열에 `"Assets/…"`가 있는 스크립트 | 그 경로 아래의 파일 |
| `StreamingAssets`, `Resources`, `AssetDatabase`, Addressables, 장면 불러오기를 쓰는 스크립트 | 그 방법으로 불러올 수 있는 모든 파일 |

이름을 단어로 비교하므로 필요보다 많이 고를 때가 있습니다.

## 놓치는 것

- `Assets`, `Packages`, `ProjectSettings` 밖의 파일은 보지 않습니다. 프로젝트가 `file:` 패키지를 쓸 때는 예외입니다.
- 다른 파일에 적어 둔 경로처럼, 스크립트가 그 밖의 방법으로 만든 경로로 찾는 `Assets` 안의 데이터 파일.
- 셰이더가 `#include`하는 파일.

매일 밤처럼 가끔은 `--compare`로 돌려 주세요. 모든 테스트를 돌린 뒤, 평소라면 건너뛰었을 테스트 중 실패한 것을
알려 줍니다.

Windows의 Unity 6.3에서 EditMode와 PlayMode를 시험했습니다. macOS와 Linux의 Unity 에디터에서는 아직 시험하지
않았습니다.

## Unity 공식 명령과 비교

Unity의 공식 명령줄 도구에도 `unity test --affected`가 있습니다. 코드 변경이 닿지 않는 테스트 어셈블리를 건너뛰며,
먼저 전체를 한 번 돌린 결과 파일이 필요합니다. 1.3.0으로 시험했을 때 데이터 파일이나 테스트 스크립트를 바꾸거나 변경이
PlayMode 테스트에 닿으면 모든 테스트를 돌렸습니다. 그 정도로 충분하다면 공식 명령을 쓰세요. 공식 도구이고, 애매하면 더
많이 돌리므로 더 안전합니다.

## 라이선스

MIT

affected-checks-for-unity는 Unity Technologies 또는 그 계열사의 후원을 받거나 제휴한 프로젝트가 아닙니다. "Unity"는
미국 및 기타 국가에서 Unity Technologies 또는 그 계열사의 상표 또는 등록 상표입니다.
