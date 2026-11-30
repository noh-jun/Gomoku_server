# Game Protocol

## 1. 범위

이 문서는 현재 Server의 게임 진행 wire protocol을 정의한다.

포함 범위는 다음과 같다.

- 게임 설정 공통 필드
- 게임 시작과 상태 snapshot
- 오목 및 오셀로 착수
- 게임 종료와 기권
- 오목 무르기
- 턴 제한시간 만료
- 게임 동작에서 발생하는 오류

Room 입장, 역할 배정과 준비 요청 자체는 Room Protocol에서 정의한다. 공통 오류 message 형식은 Error Protocol에서 정의한다.

현재 계약을 확인한 실행 코드의 기준 파일은 다음과 같다.

- `server/app/main.py`
- `server/app/protocol.py`
- `server/app/room.py`
- `server/app/game.py`
- `server/app/othello.py`
- `server/app/rules.py`
- `server/app/config.py`

테스트 코드는 분석 기준에서 제외했다.

## 2. 공통 값과 좌표

### 2.1 게임 종류

| 값 | 의미 |
|---|---|
| `GOMOKU` | 오목/Renju 규칙 게임 |
| `OTHELLO` | 오셀로 게임 |

### 2.2 돌 색상

돌 색상은 `BLACK` 또는 `WHITE` 문자열이다. 색상은 플레이어 식별자가 아니라 해당 round에서 착수하는 돌의 종류다.

### 2.3 좌표와 보드

- 좌표 원점은 보드의 좌상단이다.
- `x`는 열, `y`는 행이다.
- 유효 범위는 각각 `0` 이상 `board_size - 1` 이하다.
- `board`는 `board[y][x]` 순서의 2차원 배열이다.
- 각 교차점 값은 `"BLACK"`, `"WHITE"`, `null` 중 하나다.
- Python boolean은 integer의 하위 타입이지만 좌표에서는 integer로 인정하지 않는다.

## 3. 게임 설정 필드

다음 필드는 `connected`, `joined`, `game_start`, `game_state`에 동일한 이름으로 포함된다.

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `game_type` | string | 아니요 | `GOMOKU` 또는 `OTHELLO` |
| `board_size` | integer | 아니요 | 한 변의 교차점 수 |
| `win_length` | integer 또는 null | 예 | 오목 승리 길이. 오셀로는 `null` |
| `starting_color` | string | 아니요 | 해당 게임 종류의 선공 색상 |
| `turn_time_limit_sec` | integer 또는 null | 예 | 턴 제한시간. `null`이면 제한시간 없음 |

현재 오셀로 설정은 `board_size: 8`, `win_length: null`, `starting_color: "BLACK"`로 고정된다. 오목의 보드 크기, 승리 길이와 선공 색상은 Server 설정에서 정해진다. Room이 생성될 때 설정을 복사하므로 해당 Room의 수명 동안 바뀌지 않는다.

## 4. 게임 시작

두 플레이어가 모두 준비되면 Server가 round를 초기화한 뒤 Room의 각 멤버에게 개인화된 `game_start`를 보내고, 이어서 Room 전체에 `game_state`를 broadcast한다.

```text
각 Room 멤버: game_start
Room 전체: game_state
Lobby 전체: room_list
```

준비 요청과 준비 관련 message의 선행 순서는 Room Protocol에서 정의한다.

### 4.1 `game_start`

```json
{
  "type": "game_start",
  "your_role": "PLAYER",
  "your_color": "WHITE",
  "game_type": "GOMOKU",
  "board_size": 15,
  "win_length": 5,
  "starting_color": "WHITE",
  "turn_time_limit_sec": 30,
  "current_turn": "WHITE"
}
```

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `type` | string | 아니요 | `"game_start"` 고정 |
| `your_role` | string | 아니요 | 색상이 있으면 `PLAYER`, 없으면 `OBSERVER` |
| `your_color` | string 또는 null | 예 | 해당 Client의 현재 돌 색상. 관전자는 `null` |
| 게임 설정 필드 | 혼합 | 필드별 상이 | 3절 참조 |
| `current_turn` | string 또는 null | 예 | 첫 착수 색상. 정상 시작 시 `starting_color` |

이전 round에 승자와 패자가 모두 존재하고 패자가 선공 색상을 가지고 있지 않았다면 다음 round 시작 전에 패자에게 `starting_color`, 승자에게 반대 색상을 배정한다. 무승부나 미완료 round에서는 기존 색상을 유지한다.

## 5. 전체 상태 `game_state`

`game_state`는 Client가 보드와 진행 상태를 Server 기준으로 동기화하는 authoritative snapshot이다. Room 생성·입장, 역할 변경, 게임 시작, 착수, 무르기 응답, timeout, 플레이어 퇴장 등의 경로에서 전송될 수 있다.

### 5.1 공통 Format

```json
{
  "type": "game_state",
  "game_type": "GOMOKU",
  "board_size": 15,
  "win_length": 5,
  "starting_color": "WHITE",
  "turn_time_limit_sec": 30,
  "board": [[null]],
  "current_turn": "WHITE",
  "winner": null,
  "loser": null,
  "status": "PLAYING",
  "game_over_reason": null,
  "last_move": null,
  "turn_remaining_ms": 30000,
  "turn_revision": 1,
  "constrained_color": "WHITE",
  "forbidden_moves": []
}
```

예시의 `board`는 표기만 축약했다. 실제 배열의 행과 열 수는 모두 `board_size`다.

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `type` | string | 아니요 | `"game_state"` 고정 |
| 게임 설정 필드 | 혼합 | 필드별 상이 | 3절 참조 |
| `board` | array of array | 아니요 | 전체 보드 snapshot |
| `current_turn` | string 또는 null | 예 | 현재 착수 색상. 종료 시 `null` |
| `winner` | string 또는 null | 예 | 승자 색상 |
| `loser` | string 또는 null | 예 | 패자 색상 |
| `status` | string | 아니요 | `WAITING`, `PLAYING`, `FINISHED` |
| `game_over_reason` | string 또는 null | 예 | 9절의 종료 사유 |
| `last_move` | object 또는 null | 예 | 마지막 착수의 `{x, y}`. 착수가 없으면 `null` |
| `turn_remaining_ms` | integer 또는 null | 예 | Server가 계산한 현재 턴의 남은 시간. timer가 없거나 정지했으면 `null` |
| `turn_revision` | integer | 아니요 | Server timer 세대 식별값 |

Client는 `turn_remaining_ms`를 수신 시점의 남은 duration으로 사용해야 한다. `turn_revision`이 달라지면 이전 timer 상태를 새 snapshot으로 교체할 수 있다.

### 5.2 오목 전용 필드

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `constrained_color` | string 또는 null | 예 | 금수 규칙이 적용되는 색상. 자유 규칙이면 `null` |
| `forbidden_moves` | array of object | 아니요 | 현재 금수점 전체 목록 |

`forbidden_moves` 항목은 `x`, `y`, `forbidden_type`을 가진다. `forbidden_type`은 `double_three`, `double_four`, `overline` 중 하나다. 현재 Server는 `(y, x)` 오름차순으로 만들지만 Client는 이 순서에 의존하면 안 된다.

### 5.3 오셀로 전용 필드

오셀로 `game_state`에는 오목 전용 필드 대신 다음 필드가 포함된다.

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `score` | object | 아니요 | `BLACK`, `WHITE`별 현재 돌 수 |
| `legal_moves` | array of object | 아니요 | 현재 착수 색상이 둘 수 있는 `{x, y}` 목록 |

`PLAYING` 상태가 아니거나 `current_turn`이 없으면 `legal_moves`는 빈 배열이다.

## 6. 착수 요청 `move`

```text
Client → Server
```

```json
{
  "type": "move",
  "x": 7,
  "y": 7
}
```

| 필드 | 타입 | 필수 | 의미 |
|---|---|---:|---|
| `type` | string | 예 | `"move"` 고정 |
| `x` | integer | 예 | 착수할 열 |
| `y` | integer | 예 | 착수할 행 |

요청에는 색상을 넣지 않는다. Server가 session의 플레이어 역할과 현재 배정 색상을 사용한다. 추가 필드는 무시한다.

공통 성공 조건은 다음과 같다.

- 요청자가 해당 Room의 플레이어다.
- 두 플레이어가 존재하고 게임이 `PLAYING` 상태다.
- 무르기 응답 대기 중이 아니다.
- 제한시간이 이미 만료되지 않았다.
- 요청자의 색상이 `current_turn`과 같다.
- 좌표가 보드 범위 안의 빈 칸이다.

오목은 추가로 해당 좌표가 요청 색상의 금수점이 아니어야 한다. 오셀로는 착수로 상대 돌을 하나 이상 뒤집어야 한다.

## 7. 착수 성공

성공한 착수는 Room의 플레이어와 관전자 모두에게 다음 순서로 전달된다.

```text
move_result
→ game_state
[게임 종료 시] game_over
[게임 종료 시] Lobby 전체 room_list
```

### 7.1 공통 `move_result`

```json
{
  "type": "move_result",
  "game_type": "GOMOKU",
  "x": 7,
  "y": 7,
  "color": "WHITE",
  "next_turn": "BLACK"
}
```

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `type` | string | 아니요 | `"move_result"` 고정 |
| `game_type` | string | 아니요 | 현재 게임 종류 |
| `x`, `y` | integer | 아니요 | 받아들여진 착수 좌표 |
| `color` | string | 아니요 | 착수한 돌 색상 |
| `next_turn` | string 또는 null | 예 | 다음 착수 색상. 게임 종료 시 `null` |

### 7.2 오셀로 추가 필드

```json
{
  "type": "move_result",
  "game_type": "OTHELLO",
  "x": 2,
  "y": 3,
  "color": "BLACK",
  "next_turn": "WHITE",
  "flipped": [
    {"x": 3, "y": 3, "color": "BLACK"}
  ],
  "passed_color": null
}
```

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `flipped` | array of object | 아니요 | 뒤집힌 각 칸의 `x`, `y`, 변경 후 `color` |
| `passed_color` | string 또는 null | 예 | 합법 착수가 없어 자동 통과된 색상 |

상대 색상에 합법 착수가 없고 방금 둔 색상에는 합법 착수가 있으면 상대를 자동 통과시키며 `next_turn`은 방금 둔 색상, `passed_color`는 상대 색상이 된다.

## 8. 게임별 판정

### 8.1 오목

현재 기본 규칙은 Renju 규칙이다. `starting_color`에 금수 규칙이 적용되며 금수 착수는 돌을 놓기 전에 거절된다.

게임은 다음 경우 종료된다.

- 승리 길이를 만족함: `five_in_a_row`
- 승자 없이 보드를 모두 채움: `draw`
- 금수 적용 색상의 차례인데 모든 빈 점이 금수임: `no_forbidden_free_move`

### 8.2 오셀로

8×8 보드 중앙에 흰 돌 2개와 검은 돌 2개를 배치한 상태에서 `BLACK`이 시작한다. 착수 후 상대에게 합법 착수가 없으면 자동 통과를 적용한다.

게임은 다음 경우 종료되며 돌 수가 많은 색상이 승리한다. 돌 수가 같으면 승자와 패자가 모두 `null`이다.

- 보드가 가득 참: `board_full`
- 양쪽 모두 합법 착수가 없음: `no_legal_moves`

## 9. 게임 종료 `game_over`

```json
{
  "type": "game_over",
  "game_type": "GOMOKU",
  "winner": "WHITE",
  "loser": "BLACK",
  "reason": "five_in_a_row",
  "message": "WHITE wins."
}
```

| 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `type` | string | 아니요 | `"game_over"` 고정 |
| `game_type` | string | 아니요 | 종료된 게임 종류 |
| `winner` | string 또는 null | 예 | 승자 색상. 무승부는 `null` |
| `loser` | string 또는 null | 예 | 패자 색상. 무승부는 `null` |
| `reason` | string 또는 null | 예 | 종료 사유 |
| `message` | string | 아니요 | 현재 Server가 생성한 표시용 영문 결과 문자열 |
| `score` | object | 조건부 | 오셀로에서만 포함되는 `BLACK`, `WHITE`별 최종 돌 수 |

종료 사유 값은 `five_in_a_row`, `draw`, `no_forbidden_free_move`, `no_legal_moves`, `board_full`, `resignation`이다.

일반 착수로 종료될 때는 `move_result → game_state → game_over` 순서다. 따라서 종료 상태는 `game_over`보다 먼저 `game_state`에 반영된다.

## 10. 기권 `resign`

```text
Client → Server
```

```json
{
  "type": "resign"
}
```

현재 Room의 플레이어만 `PLAYING` 중 요청할 수 있다. 무르기 응답 대기 중에는 요청할 수 없고, 요청 처리 전에 제한시간이 만료됐다면 timeout을 먼저 처리하고 기권은 거절한다.

성공 시 요청 색상이 패자, 반대 색상이 승자가 되며 다음 순서로 broadcast한다.

```text
game_over(reason: "resignation")
→ game_state
→ Lobby 전체 room_list
```

착수 종료와 달리 기권 경로에서는 `game_over`가 `game_state`보다 먼저 전송된다.

## 11. 오목 무르기

무르기는 `GOMOKU`에서만 지원한다.

### 11.1 요청 `undo_request`

```json
{
  "type": "undo_request"
}
```

두 플레이어가 연결된 `PLAYING` 상태에서 플레이어만 요청할 수 있다. 다른 무르기 요청이나 준비 상태가 없어야 하며 요청자의 되돌릴 수 있는 최근 착수가 있어야 한다.

- 현재 차례가 요청자이면 최신 상대 착수와 그 직전 요청자 착수, 총 2개를 대상으로 한다.
- 현재 차례가 요청자가 아니면 요청자의 최신 착수 1개를 대상으로 한다.

요청이 성립하면 현재 턴 timer를 정지하고 Room의 두 플레이어에게만 `undo_requested`를 보낸다. 관전자에게는 보내지 않는다.

```json
{
  "type": "undo_requested",
  "game_type": "GOMOKU",
  "requester_color": "WHITE",
  "undo_count": 1
}
```

### 11.2 응답 `undo_response`

```json
{
  "type": "undo_response",
  "accepted": true
}
```

`accepted`는 boolean이어야 한다. 대기 중인 요청의 상대 플레이어만 응답할 수 있다.

응답이 처리되면 Room 전체에 다음 순서로 전송한다.

```text
undo_result
→ game_state
```

```json
{
  "type": "undo_result",
  "game_type": "GOMOKU",
  "accepted": true,
  "requester_color": "WHITE",
  "undone": [
    {"x": 7, "y": 7, "color": "WHITE"}
  ],
  "current_turn": "WHITE"
}
```

`undone`는 제거한 착수를 최신 순서부터 담는다. 수락하면 요청자 차례로 복구하고 턴 제한시간을 새로 시작한다. 거절하면 `undone`은 빈 배열이며, 요청 시 정지했던 남은 시간으로 timer를 재개한다.

## 12. 턴 제한시간 만료

`turn_time_limit_sec`가 `null`이 아닌 Room에서만 동작한다. 게임 시작 또는 정상적인 턴 전환 후 Server가 deadline과 `turn_revision`을 갱신한다.

### 12.1 오목

시간이 만료된 색상의 턴을 board 변경 없이 넘긴다.

```json
{
  "type": "turn_timeout",
  "game_type": "GOMOKU",
  "timed_out_color": "WHITE",
  "current_turn": "BLACK"
}
```

전송 순서:

```text
turn_timeout
→ game_state
```

오목 timeout payload에는 현재 `action`과 `move` 필드가 없다.

### 12.2 오셀로

Server가 만료된 색상의 현재 합법 착수 목록 중 하나를 임의로 선택해 착수한다.

```json
{
  "type": "turn_timeout",
  "game_type": "OTHELLO",
  "timed_out_color": "BLACK",
  "current_turn": "WHITE",
  "action": "RANDOM_LEGAL_MOVE",
  "move": {"x": 2, "y": 3}
}
```

전송 순서:

```text
turn_timeout
→ move_result
→ game_state
[자동 착수로 종료 시] game_over
[자동 착수로 종료 시] Lobby 전체 room_list
```

`turn_timeout.move`에는 선택한 `x`, `y`만 들어간다. 뒤집힌 칸, 자동 pass와 종료 결과는 이어지는 `move_result`, `game_state`, `game_over`에서 전달한다.

### 12.3 요청 처리와 동시에 만료가 확인된 경우

`move`, `undo_request`, `resign` 처리 시 이미 deadline이 지났다면 Server는 해당 요청을 적용하지 않는다. 먼저 위 timeout sequence를 Room에 broadcast한 뒤 요청 Client에게 `TURN_EXPIRED` 오류를 보낸다.

## 13. 게임 관련 오류

오류는 별도 표기가 없는 한 요청 Client에게만 전송하며 보드 상태를 변경하지 않는다. 공통 JSON envelope는 Error Protocol에서 정의한다.

| Code | 발생 조건 |
|---|---|
| `NOT_IN_ROOM` | Room 밖에서 게임 요청 |
| `PLAYER_REQUIRED` | 관전자가 플레이어 전용 요청 |
| `GAME_NOT_STARTED` | 게임 시작 전 착수 또는 진행 중이지 않은 게임 동작 |
| `GAME_ALREADY_FINISHED` | 종료된 게임에 착수 |
| `NOT_YOUR_TURN` | 자신의 색상 차례가 아닌데 착수 |
| `INVALID_MOVE` | 좌표가 integer가 아니거나 오셀로 착수가 돌을 뒤집지 못함 |
| `OUT_OF_RANGE` | 보드 범위 밖 좌표 |
| `POSITION_OCCUPIED` | 이미 돌이 있는 좌표 |
| `FORBIDDEN_MOVE` | 금수 적용 색상이 오목 금수점에 착수 |
| `TURN_EXPIRED` | 요청 처리 전에 턴 제한시간 만료 확인 |
| `RESIGN_NOT_AVAILABLE` | 게임 진행 중이 아닐 때 기권 요청 |
| `UNDO_NOT_AVAILABLE` | 무르기 조건 불충족 또는 대기 요청 없음 |
| `UNDO_ALREADY_PENDING` | 이미 무르기 응답 대기 중 |
| `UNDO_PENDING` | 무르기 응답 대기 중 착수 또는 기권 |
| `NOT_UNDO_RESPONDER` | 요청자 또는 다른 연결이 무르기 응답 |
| `UNSUPPORTED_GAME_OPERATION` | 오셀로에서 무르기 요청 |

`FORBIDDEN_MOVE`는 거절된 좌표에 돌을 놓지 않고 차례도 바꾸지 않는다. 이 오류의 추가 필드와 전체 format은 Error Protocol에서 정의한다.

## 14. 현재 메시지 순서 요약

| 동작 | Room에 전송되는 게임 메시지 순서 |
|---|---|
| 게임 시작 | 개인별 `game_start` → 전체 `game_state` |
| 정상 착수 | `move_result` → `game_state` |
| 정상 착수로 종료 | `move_result` → `game_state` → `game_over` |
| 기권 | `game_over` → `game_state` |
| 무르기 응답 | `undo_result` → `game_state` |
| 오목 timeout | `turn_timeout` → `game_state` |
| 오셀로 timeout | `turn_timeout` → `move_result` → `game_state` → 필요 시 `game_over` |

## 15. 이관 시 보존할 계약

- Client가 보낸 색상이나 보드 상태를 신뢰하지 않고 session과 Server game state로 판단한다.
- `game_state`를 전체 authoritative snapshot으로 유지한다.
- 게임별 전용 필드는 현재와 같이 조건부로 포함한다.
- 착수 성공과 종료 시의 message 순서를 보존한다.
- 오목 금수 착수는 상태 변경 없이 요청자에게만 상세 오류를 보낸다.
- 오셀로의 자동 pass와 뒤집힌 칸을 `move_result`에 표현한다.
- 무르기는 오목 전용이며 협상 중 timer를 정지한다.
- 오목 timeout은 턴 통과, 오셀로 timeout은 임의의 합법 착수로 처리한다.
- `turn_remaining_ms`는 Server 계산 duration이며 `turn_revision`과 함께 상태를 갱신한다.
