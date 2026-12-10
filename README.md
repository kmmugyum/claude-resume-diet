<p align="center">
  <img src=".github/assets/banner.svg" alt="claude-cli-token-kit: 같은 문맥을 다시 읽지 않고, 폴링에 토큰을 쓰지 않게">
</p>

<p align="center">
  <strong>오래 이어 쓰는 <code>claude -p --resume</code> 세션의 Claude Code 사용량을 줄이는 작은 스크립트 세 개.</strong>
  <br>
  데몬 없음. <code>bash</code>, <code>jq</code>, <code>python3</code>만 있으면 됩니다.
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

**① 폴링을 막습니다.** `nopoll.sh`는 PreToolUse 훅입니다. `sleep` 5초 이상, `while`/`until` 루프, `tail -f`, `watch`를 막습니다. 폴링 한 번이 곧 API 호출 한 번이고, 그때마다 문맥 전체를 다시 읽습니다. 저희 세션에서는 도구 호출의 36%가 폴링이었습니다.

**② 커지기 전에 압축합니다.** `compact_if_big.sh`는 이어 쓰는 세션의 문맥이 기준(기본 80K)을 넘으면 Sonnet으로 `/compact`를 한 번 돌립니다. 압축 지시는 미해결 문제를 미해결로 남기고, 사실마다 `[verified]`(확인함)와 `[inferred]`(추론)를 붙이게 합니다.

**③ 짐작 말고 잽니다.** `compare.py`는 바꾸기 전과 후의 사용자 턴당 가중 토큰과 API 호출 수를 부트스트랩 95% 신뢰구간과 함께 보여 줍니다.

## 빠른 시작

```bash
git clone https://github.com/kmmugyum/claude-cli-token-kit.git
cd claude-cli-token-kit
KIT=$PWD

# 1. 훅 경로를 이 폴더로 맞춥니다
sed "s#/path/to/claude-cli-token-kit#$KIT#" settings.example.json > settings.json

# 2. 훅을 켜고 세션을 시작·이어 씁니다
SID=$(claude -p "작업 시작" --settings "$KIT/settings.json" --output-format json | jq -r .session_id)
claude -p "진행 상황 확인" --resume "$SID" --settings "$KIT/settings.json"

# 3. 이어 쓴 호출이 끝날 때마다, 문맥이 80K를 넘었으면 압축합니다
"$KIT/compact_if_big.sh" "$SID"

# 4. 나중에, 바꾼 시각(UTC) 전후 사용량을 비교합니다
python3 "$KIT/compare.py" 2026-12-10T15:45
```

모든 세션에 훅을 켜려면 `settings.json`의 `hooks` 부분을 `~/.claude/settings.json`에 합치면 됩니다.

## 동작 방식

```mermaid
flowchart LR
  A[claude -p --resume] -->|Bash 도구 호출| H{nopoll.sh}
  H -->|sleep / tail -f / 루프| X[차단, exit 2<br/>모델이 턴을 끝냄]
  H -->|한 번 확인| R[실행]
  A -->|턴 끝| C{문맥 > 80K?}
  C -->|예| K[/Sonnet으로 compact/]
  C -->|아니오| N[아무것도 안 함]
```

| 파일 | 하는 일 |
|---|---|
| `nopoll.sh` | 도구 입력 JSON을 읽어 대기 패턴이면 이유와 함께 exit 2로 막습니다. 모델은 그 이유를 보고 턴을 끝냅니다. |
| `settings.example.json` | `claude --settings`에 넘길 훅 등록 예시입니다. |
| `compact_if_big.sh <sid> [max]` | 세션 로그에서 마지막 요청의 문맥 크기를 읽고, `max`를 넘으면 `/compact`를 한 번 돌립니다. |
| `compare.py <시각> [최소 턴] [glob]` | 로그의 턴을 시각 기준으로 나누고, 토큰에 가중치(입력 1, 캐시 쓰기 1.25, 캐시 읽기 0.1, 출력 5)를 준 뒤 차이를 부트스트랩합니다. |

## 실측

바꾸기 전, 오래 이어 쓴 세션 4개를 약 4시간 동안 쟀습니다.

| 병목 | 실측 | 대책 |
|---|---|---|
| 압축 없이 문맥이 커지고, 호출마다 캐시에서 다시 읽음 | 세션당 145K–295K 토큰, 가중 사용량 대부분이 캐시 읽기 | `compact_if_big.sh` |
| 폴링으로 기다림 | 도구 호출 556회 중 198회(36%) | `nopoll.sh` |


## 근거

| 단계 | 우리 실측 (원인) | 문헌 |
|---|---|---|
| nopoll | 도구 호출 556회 중 198회(36%)가 대기. 호출마다 문맥 전체를 다시 읽음 | [LLMCompiler](https://arxiv.org/abs/2312.04511): 호출을 묶어 비용 최대 6.7배↓. [ReWOO](https://arxiv.org/abs/2305.18323): 토큰 효율 5배 |
| compact | 세션 문맥 145K–295K를 호출마다 캐시에서 다시 읽음 | [The Complexity Trap](https://arxiv.org/abs/2508.21433): 같은 성공률에서 비용 약 절반. [AgentDiet](https://arxiv.org/abs/2509.23586): 입력 토큰 39.9–59.7%↓. [SWE-Pruner](https://arxiv.org/abs/2601.16746): 토큰 23–54%↓ |
| 압축 지시문 | – | [CompAct-Bench](https://arxiv.org/abs/2611.25673): 압축은 정보를 잃음. [Source-Judged Compaction](https://arxiv.org/abs/2610.20927): 요약에 근거 없는 결론이 섞임. 그래서 `[verified]`/`[inferred]` 태그를 붙임 |

문헌 수치는 각 논문 설정에서 나온 값이며(초록 확인), 이 도구의 효과가 아닙니다.

## 지금까지 결과

적용 전후, 사용자 턴당, 저희 로그에 `compare.py`를 돌린 값입니다.

| 지표 | 차이 | 95% CI | 판정 |
|---|---|---|---|
| 가중 토큰 | −103K | [−192K, +13K] | CI가 0 포함: 판단 불가 |
| API 호출 수 | −2.2 | [−7.4, +3.6] | CI가 0 포함: 판단 불가 |

적용 전 101턴, 적용 후 6턴입니다. 세 가지를 한꺼번에 바꿔서 각각의 효과는 나눌 수 없습니다. 턴이 더 쌓이면 이 표를 갱신합니다.

## 한계

- `nopoll.sh`는 5초 이상 기다려야 하는 정당한 대기도 막습니다. 긴 작업은 `nohup`이나 `tmux`로 띄우세요.
- 압축하면서 맥락을 잃을 수 있습니다. 압축 뒤 첫 응답을 확인하세요.
- `compare.py`는 턴이 시작된 시각으로 전후를 나눕니다. 같은 기간에 다른 변화가 있으면 결과가 섞입니다.

## rtk나 context-mode는 왜 안 쓰나요?

둘 다 좋은 도구입니다. 다만 Claude Code는 이미 큰 도구 출력을 파일로 저장하고 2KB 미리보기만 보여 주기 때문에, 출력을 줄이는 효과가 크지 않습니다. 긴 세션에서 비용을 만드는 것은 문맥을 다시 읽는 일과 호출 횟수입니다. ccusage는 사용량을 재 주지만 줄여 주지는 않습니다.

## 라이선스

MIT
