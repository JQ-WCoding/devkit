# devkit

[English](README.md) | 한국어

어떤 저장소, 어떤 업무 도메인에서도 같은 개발 흐름을 갖추게 해 주는 Claude Code 팀 개발 키트다. 프로젝트 규칙을 미리 싣지 않고, 특정 작업 트래커(Jira, Notion, Obsidian, GitHub Issues …)에도 의존하지 않는다. 담긴 것은 **작업 흐름**(분석 → 구현 → 검증 → 커밋 → 푸시 → PR/MR), **작업 원칙**(최소 범위, 확인한 것만 주장, 선택적 검증, 사람 승인 지점), 그리고 **저장소마다 근거 기반으로 규칙과 스킬을 키워 가는 도구**다.

스킬과 문서는 영어로 쓰여 있다. Claude는 요청마다 그 요청의 언어로 답하고(한국어로 물으면 한국어, 영어로 물으면 영어 — 세션 훅이 주입하는 원칙. 응답 언어를 고정하려면 저장소 settings가 아닌 개인 `~/.claude/settings.json`에 `"language": "korean"`을 넣는다), `devkit:setup`은 인터뷰에서 고른 언어로 저장소 문서를 쓴다.

## 구성

| 단계 | 이름 | 하는 일 |
|---|---|---|
| 상시 | 세션 훅 `using-devkit` | 세션 시작·재개·clear·압축 시점에 판단 원칙(8줄)을 주입한다. 저장소의 `CLAUDE.md`와 `docs/rules/`가 우선한다 |
| 상시 | 가드 훅 `hooks/guard.py` | 셸 명령 실행 직전에 Git·서버 기동 규칙을 코드로 강제한다 ("가드 훅" 참고) |
| 분석 | `/devkit:analyze` | 어떤 출처의 요구사항·이슈·버그든 읽고, 현재 코드 추적 → 차이 → 영향 → 공통 위험 점검 → 구현 계획을 분석 문서로 정리한 뒤 승인을 받고 승인본을 고정한다. 요청하면 교차 검증 모드로 의도 출처와 현재 상태를 서로 다른 분석가가 읽고, 코드만 근거인 항목이 규칙이 되지 않게 스크립트로 비교한 뒤 불일치만 묻는다 |
| 구현 | `/devkit:develop` | 승인된 계획 구현, DB 변경과 롤백 SQL(`00_check` → `01_change` → `99_rollback`, 실행은 사람이), 검증과 회귀 점검(실행 가능한 전제는 보고 전에 실행하고, 거짓이면 analyze로 되돌린다. `keep`/`repro` 행은 첫 수정 전에 변경 전 코드에서 `skills/check/scripts/baseline.py`로 기록하고 수정 후 비교하며, 수정 전에 이미 통과하는 repro는 analyze로 되돌린다), 요구사항별 보고 |
| 화면 | `/devkit:develop-screen` | 화면설계서(첨부·로컬 pptx, pdf, 슬라이드 이미지, 연결된 도구가 읽는 링크)로 화면을 만든다: 페이지 분리, 화면별 상태와 spec 작성, 영향 추적, DB 설계, 승인, 구현, SQL, 목업 대조, 기능 번호별 보고. 저장소별 폴더·계층·상태 기호·용어·검사는 로컬 `.devkit/develop-screen/profile.md`에서 읽는다 |
| 검증 | `/devkit:check` | 변경과 관련된 lint·타입·빌드·테스트 명령만 실행하고 실행 기록을 남긴다. 명령은 로컬 `.devkit/checks.md`나 저장소 규칙에서 가져오고, 없으면 언어와 무관한 근거(파일, CI 명령 줄, 문서의 셸 블록)로 Claude가 추론해 한 번 확인받고 기록한다 (사용자 호출 전용) |
| 실행 | `/devkit:run-app` | 저장소의 로컬 `.devkit/runtime.json`으로 앱을 사용자가 쓰는 방식 그대로 띄워(웹·API 서버, 데스크톱 앱, 시뮬레이터·에뮬레이터, 게임 빌드) 변경을 직접 눌러 볼 수 있게 한다. 단계는 상시 실행(serve)·한 번 실행(once: 빌드·설치)·넘겨 실행(launch: OS나 기기에 앱을 넘김)으로 나누고, 준비 여부는 URL·포트·로그 줄·프로세스·명령으로 확인한다. TCP 사전 점검(DB 터널), 체크아웃별 로그·상태, 워크트리별 별도 포트. `up` 뒤 열 곳과 분석 문서에서 뽑은 확인 목록을 넘기고, 사용자가 확인한 결과는 `--by user`로 기록해 human-verified로 센다. 설정 파일이 없으면 작성을 제안한다. 터널은 열지 않고, 이미 쓰이는 포트는 가로채지 않는다 |
| 커밋 | `/devkit:commit` | 지정한 파일을 저장소 Git 규칙에 맞춰 커밋한다 |
| 푸시 | `/devkit:push` | 나갈 커밋과 원격이 앞서 있는지 확인하고, 보호 브랜치·강제 푸시를 막은 뒤 푸시한다 |
| PR/MR | `/devkit:pr-publish` | 리뷰 → 제목·본문 초안 → 확인 → `gh`/`glab`으로 PR/MR 생성 또는 갱신. 원격 SHA를 고정해 리뷰한 코드만 게시하고, 그사이 원격이 바뀌면 멈춘다. `docs/rules/`나 `.claude/`를 바꾼 브랜치는 「Rules / devkit changes」 섹션을 넣는다 |
| 병렬 | `/devkit:parallel-work` | 요청을 서로 독립된 작업으로 나눠 병렬 작업자(서브에이전트, Orca·Herdr 터미널 안에서는 그 세션)에게 맡기고, 수정 작업은 작업마다 git worktree를 따로 둔다. 확인을 받은 뒤 커밋·병합·통합 점검·정리까지 한다. 수정 라운드는 지시를 모은 새 작업자에게 맡긴다 |
| 정리 | `/devkit:clean-temp` | 작업 중 남은 임시 파일(드라이런 폴더, `.bak`·`.tmp`, 루트 임시 스크립트, 캡처)과 다른 세션의 scratchpad를 나열하고, 고른 것만 OS 휴지통으로 옮긴다. 추적 파일과 보호 경로는 건드리지 않으며, 저장소별 보호 경로는 `.devkit/clean-temp/config.json`에 둔다 (사용자 호출 전용) |
| 리뷰 | `/devkit:peer-review` | 공유 브랜치에 팀원이 올린 커밋을 지난 리뷰 이후분만 검토하고(`docs/rules/` 기준 커밋 형식, 필수 수정과 선택 결함 구분, 용어집과 어긋나거나 기록 없는 전제에 기댄 지적은 질문으로, 설정된 공유 경로를 담당자 아닌 사람이 바꾼 커밋은 제안으로), 개발자별 피드백 초안을 쓰고 수정될 때까지 지적 사항을 추적한다 |
| 설정 | `/devkit:setup` | 공유 규칙 골격 `docs/rules/`(공통, Git, 환경, 빈 용어집; 필요하면 레이어 문서와 온보딩), 로컬 라우터 `CLAUDE.md`, `.gitignore`를 깐다 |
| 설정 | `/devkit:suggest-skills` | 코드 지점, 반복 작업, 사용자 교정을 근거로 규칙 행·프로젝트 스킬·에이전트를 제안하되 실수를 막을 수 있는 가장 높은 수준(구조·타입·lint/hook·테스트·문서)으로 제안하고, 고른 것만 만들며 코드 수준 강제 장치는 `analyze`로 넘긴다 |
| 설정 | `/devkit:improve-skill` | 프로젝트에서 작업하다 자꾸 교정하게 되는 그 프로젝트의 스킬(`.claude/skills` 등) 하나를 고친다. 이미 쓰고 있는 스킬과 중복되는지 먼저 검사하고, 교정마다 작성 규칙으로 원인을 진단한 뒤, 승인을 받아 그 스킬만 수정하고 점검한다. 플러그인·사용자 레벨 스킬은 대상이 아니다 (사용자 호출 전용) |
| 탐색 | 에이전트 `devkit:code-reader` | 여러 파일에 걸친 탐색을 맡아 결론만 돌려준다 (세션 모델, low effort, 읽기 전용) |
| 검증 | 에이전트 `devkit:check-runner` | 변경에 해당하는 lint·타입·빌드·테스트 명령을 실행해 종료 코드와 관련 오류만 돌려주고, 마지막 줄은 `CHECKS: PASS`, `CHECKS: PASS (<k> not run)`, `CHECKS: FAIL` 중 하나. 추론만 한 명령은 실행하지 않고 후보로 돌려주며 `CHECKS: UNCONFIRMED`로 끝난다. 의존성 설치·DB가 필요한 테스트·서버 기동은 하지 않고 `needs install` / `not run`으로 남긴다 (세션 모델, low effort, 소스 수정 없음) |
| 화면 | 에이전트 `devkit:spec-analyst` | 설계서 페이지(텍스트, 노트, 목업)를 develop-screen spec 양식으로 정리한다. 추정은 `Estimate:`, 애매한 상태는 확인 필요로 남긴다 (세션 모델, spec 파일만 쓴다) |
| 검증 | 에이전트 `devkit:verifier` | 분석 문서나 화면 spec의 요구사항·유지 항목별로 diff를 대조해 met / not met / cannot tell 을 `file:line` 근거와 함께 판정하고, 실행 가능한 전제는 실행 기록으로 판정하며(`keep`은 before + after `same`, `repro`는 before `red` + after `green`이면 met), 마지막 줄은 `VERDICT: PASS` / `VERDICT: PASS (<k> not run)`(PARTIAL로 기록) / `VERDICT: FAIL` (세션 모델·effort, 읽기 전용) |

`analyze`의 공통 위험 체크리스트는 어느 도메인에서나 되풀이되는 실패 지점을 다룬다. 이번 변경에 해당하는 질문만 골라 `file:line` 근거나 "확인 필요"로 답한다.

| 영역 | 질문 예 |
|---|---|
| 데이터 · 트랜잭션 | 중간에 실패하면 무엇이 남는가? |
| 동시성 · 중복 | 둘이 동시에 바꾸면? 같은 요청이 두 번 오면? |
| 상태 | 취소하면 원래 처리의 흔적이 모두 되돌아가는가? |
| 숫자 · 시간 | 반올림은 어디서 하나? "오늘"은 어느 시간대인가? |
| 권한 · 보안 | ID만 바꾸면 남의 데이터가 보이지 않는가? |
| 외부 연동 | 상대가 응답하지 않으면 결과를 어떻게 확인하나? |
| 대량 · 성능 | 목록 한 줄마다 DB를 부르지 않는가? |
| 이력 · 운영 | 누가 바꿨는지 남는가? 실패하면 다시 돌릴 수 있나? |
| 배포 · 호환 | 옛 코드가 새 스키마에서도 도는가? 되돌릴 수 있나? |
| 표시 · 오류 | 실패를 성공처럼 숨기지 않는가? |

바뀌는 파일의 언어(GitHub Octoverse 2025 상위 10개 + Kotlin)에 맞는 설계 원칙(SOLID, DRY, 상속보다 합성, 언어 관용구)도 이번 변경에서 신호가 보이는 것만 최대 3개 추천한다. 요구사항이 아니라 추천이며, 프로젝트는 채택·제외를 레이어 문서에 기록하고 제외한 원칙은 다시 추천하지 않는다.

조건이 맞을 때 `suggest-skills`가 제안하는 청사진: 프로젝트 전용 흐름 스킬(`analyze`·`develop` 위에 이 저장소만의 단계를 더함), `db-analyst`·`knowledge-reader`·형식별 analyst 에이전트, `visual-docs`, 외부 도구 스킬.

## 작업 흐름

어느 저장소에서나 같은 순서로 진행한다. 색칠된 곳에서 사람이 결정한다. 계획 승인은 사람이 정해야 할 것(열린 질문, DB 변경, 공용 모듈, 삭제)이 있을 때만 멈추고, 그 밖에는 계획을 보여준 뒤 진행한다.

```mermaid
flowchart LR
  A["analyze"] --> H1(["계획 승인 (필요할 때)"]) --> D["develop"] --> C["check (선택)"] --> CM["commit"] --> P["push"] --> R["pr-publish: 리뷰"] --> H2(["게시 확인"]) --> PR["PR/MR 게시"]
  classDef human fill:#e8eefb,stroke:#2f5bd3,color:#1e3a8a
  class H1,H2 human
```

1. 저장소에서 처음: `/devkit:setup` → 인터뷰 질문 몇 개에 답하고 설정 계획을 승인하면 규칙 골격이 생긴다.
2. 작업마다: `/devkit:analyze <이슈 링크, 파일 또는 요구사항>` → 물으면 승인 → `/devkit:develop` (점검은 `check-runner`가 돌리고, 완료 보고 전에 `verifier`가 분석 문서 기준으로 판정한다) → 필요하면 `/devkit:check` → `/devkit:commit` → `/devkit:push` → `/devkit:pr-publish`.
3. 리뷰어로서: `/devkit:peer-review` → 지난번 이후 팀원이 공유 브랜치에 올린 것을 리뷰한다. 첫 실행 때 `docs/rules/git.md`로부터 `.devkit/peer-review/config.json`을 만든다.
4. 서로 독립된 요청 여러 개를 한 번에: `/devkit:parallel-work <번호 붙인 요청들>` → 열린 질문이 있으면 작업 분할 승인 → 작업자 병렬 실행 → 커밋·병합·통합 점검 확인.
5. 가끔: `/devkit:suggest-skills` → 이 저장소의 규칙 행·스킬·에이전트 후보를 근거와 함께 받고, 고른 것만 만든다. Claude가 먼저 제안하지 않으니 자주 반복된다고 느낄 때 직접 실행한다. 자꾸 교정하게 되는 프로젝트 스킬은 `/devkit:improve-skill <name>`으로 고친다.

분석 문서, 고정된 승인본 `analysis.approved.md`, 교차 검증 실행(`cross-check/`), 작업 SQL은 `<repo>/.devkit/work/<작업 ID>/`에 둔다 (Git 제외). 실행 기록(`check-runner`, `verifier`, 런타임·DB·baseline 판정)은 그 아래 `runs/`에 JSON으로 남는다. `skills/check/scripts/record_run.py`가 쓰며(스키마 `devkit.run/1`), 작업 ID가 없으면 `.devkit/runs/`에 둔다. 보고에는 이 스크립트가 출력하는 판정 단어(`PASS`, `FAIL`, `PARTIAL`)를 그대로 쓴다. PARTIAL·FAIL인 점검·검증 기록에는 남은 항목이 함께 적힌다. `run-app up`은 `up` 기록(기동만 함, 확인 아님)을 남기고, 앱을 직접 눌러 본 확인은 Claude가 했든 사용자가 했든 `runtime` 기록이다.

작업이 어디까지 왔는지는 규칙 하나 `skills/check/scripts/task_status.py`(사례는 `task_status_cases.json`, kitdeck도 같은 파일을 읽는다)로 정한다: 분석 → 승인 → 점검 → 동작 확인 → 검증 → **완료**. 완료는 마지막 verifier가 PASS 또는 PASS (k not run)이고, 그 뒤에 새 기록이 없으며, 최신 점검과 동작 확인이 FAIL이 아닐 때다. 사용자 확인은 표시일 뿐 필수 단계가 아니고, 중간까지만 진행한 작업은 도달한 단계로 보일 뿐 멈춘 것으로 보이지 않는다. `devkit:develop`은 verifier를 마지막에 돌리고 보고를 `STATUS:` 줄로 끝낸다.

## 저장소 설정

`/devkit:setup`은 저장소를 먼저 읽고, 알아낼 수 없는 것만 묻는다.

| 단계 | 하는 일 |
|---|---|
| 1. 스캔 | 스크립트가 언어와 무관한 근거(구조, CI, 설정 파일의 포트·프로필, 스키마 폴더, 공용 모듈, 기존 커밋 관례)를 모으고, Claude가 그것이 가리키는 빌드·설정 파일을 읽어 기술 스택과 검사 명령을 정한다 |
| 2. 인터뷰 | 스캔으로 정할 수 없는 것만 두세 번에 나눠 묻는다. 질문마다 추천안이 붙는다 |
| 3. 계획 승인 | 만들 파일 목록을 먼저 보여 준다. 승인 전에는 아무것도 쓰지 않는다 |
| 4. 작성 | 근거가 있는 내용만 쓴다. 이미 있는 문서는 덮어쓰지 않고 빠진 부분만 더한다. Claude의 앱 기동을 허용했다면 `/devkit:run-app`용 로컬 `.devkit/runtime.json`도 함께 쓴다 |
| 5. 점검 | 깨진 링크, 비밀값처럼 생긴 값, 채우지 않은 빈칸을 검사한다 |

인터뷰에서 묻는 질문 예:

- 직접 확인용으로 Claude가 앱(서버·데스크톱 앱·시뮬레이터 등)을 띄우고 내려도 되나요?
- DB 쓰기 SQL은 누가 실행하나요?
- 커밋·푸시·PR은 어디까지 맡길까요?
- 커밋과 PR에 AI 표기를 넣을까요?
- 팀원 모두 devkit을 쓰나요?
- 스캔에서 찾은 로컬 포트·프로필이 맞나요?

끝나면 저장소에 생기는 것:

```text
my-repo/
├─ docs/rules/              # Git: 팀 규칙의 단일 출처
│  ├─ README.md             #   목차
│  ├─ common.md             #   작업 원칙, 먼저 물을 것, 실행, 검증
│  ├─ git.md                #   커밋 형식, 브랜치, PR/MR, 금지 사항
│  ├─ environments.md       #   로컬·배포 환경 값과 출처
│  └─ backend.md …          #   계층별 문서 (필요할 때)
├─ docs/guide/              # Git: 신규 팀원 온보딩 (선택)
├─ .gitignore               # 로컬 파일 제외 줄 추가
├─ CLAUDE.md                # 기본은 로컬: docs/rules로 가는 링크만
└─ .claude/settings*.json   # AI 표기 설정: 팀 전체가 쓰면 settings.json, 아니면 settings.local.json
```

`CLAUDE.md`는 규칙을 복사하지 않고 `docs/rules/`로 링크만 건다. 그래서 규칙을 고칠 곳은 한 군데뿐이다.

### 팀에 적용하기

설치는 사람마다, setup은 저장소마다 한 번이다.

| 누가 | 순서 |
|---|---|
| 처음 한 사람 | devkit 설치 → 저장소에서 `/devkit:setup` → 생긴 파일 커밋·푸시 |
| 나머지 팀원 | devkit 설치 → `git pull` → 바로 `/devkit:analyze`로 시작. setup은 하지 않는다 |

devkit 스킬은 `docs/rules/`를 직접 읽는다. 규칙을 바꿀 때도 이 폴더만 고쳐 커밋하면 모두에게 반영된다.

## 요구 사항

**Python 3.8+.** 훅, 스캔, 점검기가 모두 Python으로 돈다. 다른 런타임은 필요 없다. 단 Windows에서는 훅을 띄우는 데 Git Bash가 필요하다.

| OS | 설치 | 확인 |
|---|---|---|
| macOS | 기본 포함 (없으면 `xcode-select --install` 또는 `brew install python`) | `python3 --version` |
| Linux | 배포판 패키지 (`apt install python3` 등) | `python3 --version` |
| Windows | python.org 또는 Microsoft Store의 Python, 그리고 Git Bash(Git for Windows) | 새 터미널에서 `py --version` |

훅은 플러그인 옵션 **Python command**의 명령(비어 있으면 `python3`)을 `sh`(Windows는 Git Bash)로 실행한다. Windows에서는 `python3`가 실제 Python이 아니라 `WindowsApps`의 Microsoft Store 스텁인 경우가 많고, python.org의 예전 설치 프로그램은 `python3`를 아예 만들지 않아 훅이 실패한다. 이때는 옵션을 `py`(`C:\Windows\py.exe` 런처) 또는 `python.exe` 전체 경로(`where.exe python py`로 확인)로 바꾼다: `/plugin` > devkit > Configure options > Python command, 그다음 Claude Code를 재시작한다. 훅이 시작되지 못해도 세션을 막지는 않는다 (`onFailure: continue`).

**작업 문서 언어.** devkit은 분석 문서, 결정 기록, 실행 기록 문구를 영어로 쓴다. `/devkit:setup` 인터뷰에서 고른 문서 언어로 이 설정을 맞춰 준다. 직접 바꾸려면 `/plugin` > devkit > Configure options > Work document language를 설정하고(예: `한국어`) Claude Code를 재시작한다. 저장소 규칙이 언어를 정하면 그쪽이 우선한다. 템플릿 제목, ID, 판정 단어, `STATUS:` 줄은 그대로 두므로 kitdeck 같은 도구는 똑같이 동작한다.

**kitdeck.** [kitdeck](https://github.com/JQ-WCoding/kitdeck) 터미널(`KITDECK_SESSION` 설정됨)이나 Herdr 터미널(`HC_TERMINAL_ID` 설정됨, 파일은 kitdeck의 Herdr mod가 읽는 `~/.local/state/kitdeck/status`) 안에서만 훅이 세션이 실행 중인 devkit 스킬·에이전트나 사용자 입력 대기 여부를 상태 파일에 적고, kitdeck이 세션별로 보여 준다. 그 밖에서는 아무 일도 하지 않는다.

## 설치

필요한 것: Claude Code, Python 3.8+, Git. PR/MR 게시에는 `gh` 또는 `glab`.

GitHub에서 ([JQ-WCoding/devkit](https://github.com/JQ-WCoding/devkit)):

```bash
claude plugin marketplace add JQ-WCoding/devkit
claude plugin install devkit@devkit
```

세션 안에서: `/plugin marketplace add JQ-WCoding/devkit` 후 `/plugin install devkit@devkit`. 설치 후 Claude Code를 재시작한다.

zip 파일로 (GitHub 저장소에 접근할 수 없는 팀원):

1. `devkit.zip`을 지우지 않을 고정된 곳에 푼다. 정리하다 지울 수 있는 다운로드 폴더는 피한다. 업데이트 때 이 폴더를 다시 쓴다. 그 폴더 바로 아래에 `.claude-plugin` 폴더가 보여야 한다 (`devkit/devkit/`처럼 한 번 더 생겼으면 안쪽 폴더를 쓴다).
2. 등록과 설치:

   ```bash
   claude plugin marketplace add <압축을 푼 폴더>
   claude plugin install devkit@devkit
   ```

3. Claude Code를 다시 열고 `/devkit:`을 입력한다. setup, analyze, commit 같은 스킬이 뜨면 설치된 것이다.

새 버전 zip을 받으면 기존 폴더를 지우고 같은 자리에 새로 푼 뒤, 아래 업데이트 명령을 실행한다.

업데이트: `claude plugin marketplace update devkit` → `claude plugin update devkit@devkit` → Claude Code 재시작.

## 팀 저장소에서 기본 활성화

선택 사항이며 직접 넣는다: zip으로 devkit을 받은 팀원은 GitHub 저장소에 접근하지 못할 수 있어서 `devkit:setup`은 이 키를 쓰지 않는다. 모든 팀원이 접근할 수 있다면 팀 저장소의 `.claude/settings.json`(Git 추적)에 아래를 넣는다. 팀원이 저장소를 신뢰하면 marketplace가 등록되고 플러그인이 활성화된다.

```json
{
  "extraKnownMarketplaces": {
    "devkit": { "source": { "source": "github", "repo": "JQ-WCoding/devkit" } }
  },
  "enabledPlugins": { "devkit@devkit": true }
}
```

- 다른 Git 호스트의 미러라면: `{ "source": "git", "url": "https://<host>/<group>/devkit.git" }`.
- 팀원마다 `claude plugin install devkit@devkit --scope project`로 한 번 내려받아야 할 수 있다.
- 이 경우 `.gitignore`는 `.claude/` 전체를 무시하지 말고 `.claude/*`와 `!.claude/settings.json`으로 둔다 (`devkit:setup`이 인터뷰에서 묻는다).

## 가드 훅

예외 없이 매번 지켜야 하는 규칙은 산문(권고)이 아니라 코드(결정적)로 강제한다. 산문에는 판단이 필요한 원칙만 남겨 세션당 토큰을 줄인다. 훅은 Python command 옵션의 명령(비어 있으면 `python3`)을 macOS·Linux는 `sh`, Windows는 Git Bash로 실행한다.

| 판정 | 명령 (Bash·PowerShell 도구) |
|---|---|
| 거부 | `git add .`, `-A`, `-u`; `git commit -a`, `-n`, `--no-verify`; `git push -f`, `--force`, `+ref`, `--no-verify`; `-m`, heredoc, `-F` 파일로 AI 표기(`Co-Authored-By: Claude`, `Generated with Claude Code`)가 들어간 커밋 메시지 |
| 확인 | `--force-with-lease`, `--amend`, 보호 브랜치(`main`, `master`, `release/*`, `prod*`)로의 푸시, 서버·컨테이너 기동(`bootRun`, `spring-boot:run`, `npm run dev`, `docker compose up` 등). 단 저장소의 `.devkit/guard.json` `allow_server` 패턴과 맞으면 통과하고, `.devkit/runtime.json`이 있으면 안내 문구가 `devkit:run-app`을 가리킨다 |
| 거부 (zsh만) | bash는 그대로 넘기지만 zsh에서는 실패하는 따옴표 없는 단어: `echo ====` 구분선이나 `[ "$a" == "$b" ]`처럼 `==`로 시작하는 단어, `VAR==x`의 값, `--include=*.java` 같은 옵션 글롭. 메시지에 따옴표를 붙인 형태(`'===='`, `--include='*.java'`)를 알려준다 |

- 끄기: `/plugin` > devkit > Configure options > Git guard (사용자별), 또는 settings `env`에 `DEVKIT_GUARD=off` (저장소 단위로 정할 때). 옵션을 바꾼 뒤에는 Claude Code를 재시작한다.
- AI 표기를 허용하는 저장소: settings `env`에 `DEVKIT_AI_TRAILER=allow`.
- 표기 자체를 쓰지 않게 하는 설정(`"attribution": {"commit": "", "pr": ""}`)은 `devkit:setup`이 인터뷰 답에 따라 쓴다.
- 가드 오류는 작업을 막지 않는다 (`onFailure: continue`). 애매한 명령은 통과시킨다 (오탐보다 미탐).
- 테스트: `python3 -I hooks/guard_test.py`, `python3 -I hooks/session_start_test.py`, `python3 -I hooks/kitdeck_status_test.py`, `python3 -I skills/setup/scripts/plugin_option_test.py`; 하네스·실행 기록: `python3 -I skills/run-app/scripts/runtime_test.py`, `python3 -I skills/check/scripts/record_run_test.py`, `python3 -I skills/check/scripts/task_status_test.py`; 설계서 분리: `python3 -I skills/develop-screen/scripts/extract_deck_test.py`; 교차 검증: `python3 -I skills/analyze/scripts/cross_check_test.py`

## 원칙 변경과 스킬 추가

- 작업 원칙: `skills/using-devkit/SKILL.md`. 모든 세션에 들어가므로 짧은 판단 규칙만 둔다. 코드로 판정할 수 있는 규칙은 `hooks/guard.py`에, 케이스는 `guard_test.py`에 넣는다.
- 새 스킬: `skills/suggest-skills/references/skill-authoring.md`를 따르고 `python3 -I skills/suggest-skills/scripts/check_skill.py skills/<name>`으로 점검한다.
- 매니페스트 점검: `claude plugin validate .`
- 설치본은 버전 단위다. 팀에 변경을 배포하려면 `.claude-plugin/plugin.json`의 `version`을 올린다 (같은 버전에서는 `plugin update`가 변경을 무시한다). 버전을 올린 커밋이 `main`에 푸시되면 `vX.Y.Z` 태그와 GitHub 릴리스가 자동으로 만들어진다(`.github/workflows/release.yml`). 자동 작성된 릴리스 본문은 필요하면 GitHub에서 고친다.
- 프로젝트마다 다른 것(모듈명, 경로, 명명 규칙)은 devkit에 넣지 않는다. 각 저장소의 `docs/rules/`와 `.claude/`에 둔다.
- 새 규칙이나 스킬 단계는 그것이 있었으면 막았을 실제 실패(커밋, 세션 발췌, 실행 기록)를 근거로 단다. 리뷰나 다른 도구에서 온 아이디어는 그런 실패가 나타날 때까지 후보로 둔다.
- 프롬프트는 핵심만 남기고 필요한 시점에만 로드한다: 참조 파일은 `SKILL.md`(또는 그것이 링크한 참조)에서 언제 읽는지와 함께 링크한다. `python3 -I tests/load_structure_test.py`가 이를 검사하고 상시 로드·스킬별 단어 수를 출력한다(상한 없음). 모든 `*_test.py`는 PR과 `main` push 때(`.github/workflows/test.yml`), 그리고 태그 전에 다시 실행된다.

## 상태

0.15.4 · 2026-11-23. MIT 라이선스로 배포한다 (`LICENSE` 참고).
