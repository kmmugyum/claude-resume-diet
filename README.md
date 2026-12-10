<p align="center">
  <img src=".github/assets/banner.svg" alt="claude-resume-diet: 같은 컨텍스트를 반복해 읽지 않고, 폴링에 토큰을 쓰지 않게">
</p>

<p align="center">
  <strong><code>claude -p --resume</code>으로 오래 돌리는 세션의 토큰 사용량을 줄이는 스크립트 3개</strong>
  <br>
  따로 띄울 데몬은 없습니다. <code>bash</code>, <code>jq</code>, <code>python3</code>만 있으면 됩니다.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/shell-bash-4EAA25?logo=gnubash&logoColor=white" alt="bash">
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/Claude%20Code-hooks-D97757" alt="Claude Code hooks">
</p>

<p align="center">
  <a href="#빠른-시작">빠른 시작</a> &bull;
  <a href="#동작-방식">동작 방식</a> &bull;
  <a href="#실측">실측</a> &bull;
  <a href="#근거">근거</a> &bull;
  <a href="#한계">한계</a>
</p>

<p align="center">
  <a href="README_en.md">English</a> &bull;
  <a href="README.md">한국어</a>
</p>

<br>

**① 폴링 차단.** Claude는 작업을 기다릴 때 `sleep`이나 `tail -f`를 반복해서 부릅니다. 이 호출마다 컨텍스트 전체를 처음부터 다시 읽습니다. `nopoll.sh`는 이런 대기 명령을 실행 전에 막는 훅입니다.

**② 자동 압축.** 세션을 재개할 때마다 컨텍스트가 쌓이고, 쌓인 만큼 매 호출 비용이 커집니다. `compact_if_big.sh`는 컨텍스트가 80K를 넘으면 Sonnet으로 `/compact`를 한 번 실행합니다. 압축 지시문에는 미해결 문제를 해결된 것처럼 적지 말라는 규칙이 들어 있습니다.

**③ 전후 비교.** 설정을 바꾼 뒤 실제로 줄었는지는 재 봐야 압니다. `compare.py`는 바꾼 시각 전후로 턴당 토큰과 API 호출 수를 비교하고 95% 신뢰구간을 함께 보여 줍니다.

## 빠른 시작

```bash
git clone https://github.com/kmmugyum/claude-resume-diet.git
cd claude-resume-diet
DIET=$PWD

# 1. 훅 경로를 이 폴더로 맞춥니다
sed "s#/path/to/claude-resume-diet#$DIET#" settings.example.json > settings.json

# 2. 훅을 켠 채로 세션을 시작하고 재개합니다
SID=$(claude -p "작업 시작" --settings "$DIET/settings.json" --output-format json | jq -r .session_id)
claude -p "진행 상황 확인" --resume "$SID" --settings "$DIET/settings.json"

# 3. 재개한 호출이 끝나면, 컨텍스트가 80K를 넘었을 때만 압축합니다
"$DIET/compact_if_big.sh" "$SID"

# 4. 적용 시각(UTC) 전후의 사용량을 비교합니다
python3 "$DIET/compare.py" 2026-12-10T15:45
```

모든 세션에 훅을 적용하려면 `settings.json`의 `hooks` 항목을 `~/.claude/settings.json`에 옮겨 넣습니다.

## 동작 방식

```mermaid
flowchart LR
  A[claude -p --resume] -->|Bash 도구 호출| H{nopoll.sh}
  H -->|sleep / tail -f / 루프| X[차단, exit 2<br/>모델이 턴을 끝냄]
  H -->|한 번 확인| R[실행]
  A -->|턴 끝| C{컨텍스트 > 80K?}
  C -->|예| K[/Sonnet으로 compact/]
  C -->|아니오| N[아무것도 안 함]
```

| 파일 | 하는 일 |
|---|---|
| `nopoll.sh` | Bash 명령이 대기 패턴(5초 이상 `sleep`, `while`/`until` 루프, `tail -f`, `watch`)이면 exit 2로 막고 이유를 돌려줍니다. Claude는 이유를 읽고 턴을 끝냅니다. |
| `settings.example.json` | `claude --settings`에 넘길 훅 설정 예시 |
| `compact_if_big.sh <sid> [max]` | 세션 로그에서 마지막 요청의 컨텍스트 크기를 읽습니다. `max`(기본 80K)를 넘으면 `/compact`를 실행합니다. |
| `compare.py <시각> [최소 턴] [glob]` | 로그의 턴을 지정 시각 전후로 나눕니다. 토큰마다 가중치(입력 1, 캐시 쓰기 1.25, 캐시 읽기 0.1, 출력 5)를 곱해 더하고, 부트스트랩으로 차이의 신뢰구간을 구합니다. |

## 실측

도입 전에 재개 세션 4개를 약 4시간 동안 기록했습니다.

| 병목 | 실측 | 대응 |
|---|---|---|
| 압축 없이 컨텍스트가 커지고, 매 호출 캐시에서 다시 읽음 | 세션당 145K–295K 토큰. 가중 사용량의 대부분이 캐시 읽기 | `compact_if_big.sh` |
| 폴링으로 대기 | 도구 호출 556회 중 198회(36%) | `nopoll.sh` |

## 근거

같은 방향의 효과를 보고한 논문입니다. 수치는 각 논문 설정에서 나온 값이고, 이 도구로 잰 값이 아닙니다(초록 기준).

| 대응 | 논문 |
|---|---|
| 호출 수 줄이기 (`nopoll.sh`) | [LLMCompiler](https://arxiv.org/abs/2312.04511): 호출을 묶어 ReAct 대비 비용 최대 6.7배 절감. [ReWOO](https://arxiv.org/abs/2305.18323): 토큰 효율 5배 |
| 컨텍스트 줄이기 (`compact_if_big.sh`) | [The Complexity Trap](https://arxiv.org/abs/2508.21433): 성공률을 유지하며 비용 약 절반. [AgentDiet](https://arxiv.org/abs/2509.23586): 입력 토큰 39.9–59.7% 감소. [SWE-Pruner](https://arxiv.org/abs/2601.16746): 토큰 23–54% 감소 |
| 압축 지시문의 안전장치 | [CompAct-Bench](https://arxiv.org/abs/2611.25673): 압축 과정에서 정보가 빠짐. [Source-Judged Compaction](https://arxiv.org/abs/2610.20927): 요약에 근거 없는 결론이 섞임. 그래서 사실마다 `[verified]`/`[inferred]`를 붙입니다. |

## 결과

적용 시각 전후로 사용자 턴당 사용량을 `compare.py`로 비교한 값입니다.

| 지표 | 차이 | 95% CI |
|---|---|---|
| 가중 토큰 | −140K | [−188K, −94K] |
| API 호출 수 | −4.0 | [−6.2, −1.9] |

적용 전 89턴, 적용 후 45턴. 세 가지를 한꺼번에 바꿔서 각각의 효과는 나눌 수 없습니다.

## 한계

- `nopoll.sh`는 꼭 필요한 5초 이상 대기도 막습니다. 오래 걸리는 작업은 `nohup`이나 `tmux`로 띄웁니다.
- 압축하면 일부 내용이 빠질 수 있습니다. 압축 직후의 첫 응답은 직접 확인하는 편이 안전합니다.
- `compare.py`는 턴이 시작된 시각으로 전후를 나눕니다. 같은 기간에 다른 설정도 바꿨다면 효과가 섞입니다.

## rtk나 context-mode를 쓰지 않은 이유

둘 다 도구 출력을 줄이는 도구입니다. Claude Code는 큰 출력을 이미 파일로 빼고 2KB 미리보기만 컨텍스트에 넣습니다. 그래서 출력을 더 줄여도 효과가 작습니다. 긴 세션의 비용은 컨텍스트를 반복해 읽는 데서, 그리고 호출 횟수에서 나옵니다. ccusage는 사용량을 보여 주지만 줄이지는 않습니다.

## 라이선스

MIT
