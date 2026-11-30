# Room Protocol

## 1. 범위

이 문서는 현재 Server의 Room 목록, 생성, 입장, 퇴장, 역할 변경, 멤버 목록과 준비 상태 프로토콜을 정의한다.

포함 범위는 다음과 같다.

- 연결 시 제공되는 Room 생성 capability
- `get_room_list`와 `room_list`
- `create_room`과 생성 후 입장 handshake
- `join_room`과 입장 handshake
- `leave_room`과 연결 종료에 따른 Room 퇴장
- `become_player`와 `become_observer`
- `room_members`
- `ready`, `ready_confirmed`, `player_ready`
- Room 상태 변화에 따른 Lobby 목록 갱신

게임 시작 이후의 보드 상태와 진행 메시지는 Game Protocol에서 정의한다. 이 문서에는 Room 준비 완료가 게임 시작 메시지를 발생시킨다는 경계와 순서만 기록한다.

현재 계약을 확인한 실행 코드의 기준 파일은 다음과 같다.

- `server/app/protocol.py`
- `server/app/main.py`
- `server/app/connection.py`
- `server/app/room.py`
- `server/app/room_manager.py`
- `server/app/room_name.py`
- `server/app/config.py`
- `server/app/game_type.py`
- `server/app/errors.py`

테스트 코드는 분석 기준에서 제외했다.

## 2. Room 기본 계약

### 2.1 인원과 역할

하나의 Room에는 최대 99명의 멤버가 들어갈 수 있다.

| 구분 | 최대 인원 |
|---|---:|
| 전체 Room 멤버 | 99 |
| 플레이어 | 2 |
| 관전자 | 전체 멤버 한도 안에서 나머지 인원 |

Room에 처음 들어온 멤버의 역할은 항상 `OBSERVER`다. Room 생성자도 예외가 아니며, 플레이어가 되려면 입장 후 `become_player`를 요청해야 한다.

### 2.2 Room ID

Room ID는 Server가 생성한다. Client는 Room 생성 시 ID를 지정할 수 없다.

```text
room_001
room_002
room_003
...
```

번호는 Server process 안에서 증가하며 제거된 Room의 번호를 다시 사용하지 않는다. 숫자 부분은 최소 세 자리로 표시된다.

### 2.3 Room 이름

Room 이름은 다음 순서로 정규화한다.

```text
string 타입 확인
→ Unicode NFKC 정규화
→ 앞뒤 공백 제거
→ 길이 확인
→ 금지 Unicode category 확인
```

| 항목 | 계약 |
|---|---|
| 입력 타입 | string |
| 허용 길이 | 정규화 후 1~30 Unicode code point |
| 앞뒤 공백 | 제거 |
| 내부 공백 | 보존 |
| Unicode 정규화 | NFKC |
| 금지 category | `Cc`, `Cs`, `Zl`, `Zp` |
| 중복 비교 | 정규화된 이름에 Unicode `casefold()` 적용 |

대소문자만 다르거나 `casefold()` 결과가 같은 이름은 중복 Room 이름으로 처리한다.

### 2.4 Room 상태

Lobby에 표시되는 Room `status`는 다음 규칙을 따른다.

- 플레이어가 2명 미만이면 게임 엔진 상태와 관계없이 `WAITING`
- 플레이어가 2명이면 게임 엔진의 `WAITING`, `PLAYING`, `FINISHED` 상태 사용

## 3. Room 생성 capability

WebSocket 연결 직후 전송되는 `connected` message에는 `supported_game_types`와 `room_creation_options`가 포함된다.

```json
{
  "supported_game_types": ["GOMOKU", "OTHELLO"],
  "room_creation_options": {
    "GOMOKU": {
      "turn_time_limits": [null, 5, 10, 15, 30, 60],
      "timeout_action": "SKIP_TURN"
    },
    "OTHELLO": {
      "turn_time_limits": [null, 5, 10, 15, 30, 60],
      "timeout_action": "RANDOM_LEGAL_MOVE"
    }
  }
}
```

위 JSON은 `connected` 전체 message 중 Room 생성 기능이 소유하는 필드만 나타낸다.

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `supported_game_types` | array of string | 예 | 아니요 | Room 생성 시 선택할 수 있는 게임 종류 |
| `room_creation_options` | object | 예 | 아니요 | 게임 종류별 Room 생성 option |

각 게임 option은 다음 필드를 가진다.

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `turn_time_limits` | array | 예 | 아니요 | 허용되는 제한시간. 현재 `[null, 5, 10, 15, 30, 60]` |
| `timeout_action` | string | 예 | 아니요 | 제한시간 만료 시 게임 동작 |

현재 게임별 timeout action은 다음과 같다.

| Game type | Timeout action |
|---|---|
| `GOMOKU` | `SKIP_TURN` |
| `OTHELLO` | `RANDOM_LEGAL_MOVE` |

이 절은 Room 생성 시 Server가 광고하는 option 값만 정의한다. 각 timeout action의 실제 게임 동작과 전송 순서는 Game Protocol에서 정의한다.

## 4. `get_room_list`

### 4.1 방향과 사용 조건

```text
Client → Server
```

인증 여부와 현재 Room 입장 여부에 대한 제한이 없다.

### 4.2 Format

```json
{
  "type": "get_room_list"
}
```

현재 decoder는 `type` 이외의 추가 필드를 무시한다.

### 4.3 성공 응답

Server는 요청 Client에게 현재 `room_list` snapshot을 한 번 전송한다.

## 5. `room_list`

### 5.1 방향과 발생 조건

`room_list`는 다음 두 방식으로 전송된다.

```text
Server → 요청 Client
```

- WebSocket 연결 직후 `connected` 다음
- 유효한 `get_room_list` 요청에 대한 응답

```text
Server → 현재 Lobby에 있는 모든 Client
```

- Room 생성 성공
- Room 입장 성공
- 명시적 Room 퇴장 또는 연결 종료 처리
- 플레이어·관전자 역할 변경
- 준비 완료로 게임이 시작됨
- 게임 종료로 Lobby에 표시되는 상태가 변경됨

게임 진행에서 발생하는 Lobby 갱신 조건은 Game Protocol에서 정의한다.

### 5.2 Format

```json
{
  "type": "room_list",
  "rooms": [
    {
      "room_id": "room_001",
      "room_name": "Friendly Room",
      "game_type": "GOMOKU",
      "board_size": 15,
      "win_length": 5,
      "players": 3,
      "max_players": 99,
      "player_count": 2,
      "max_game_players": 2,
      "members": 3,
      "max_members": 99,
      "observers": 1,
      "status": "WAITING",
      "turn_time_limit_sec": null
    }
  ]
}
```

Room이 없으면 `rooms`는 빈 array다.

```json
{
  "type": "room_list",
  "rooms": []
}
```

### 5.3 Room summary 필드

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `room_id` | string | 예 | 아니요 | Server가 생성한 Room 식별자 |
| `room_name` | string | 예 | 아니요 | 정규화된 Room 표시 이름 |
| `game_type` | string | 예 | 아니요 | `GOMOKU` 또는 `OTHELLO` |
| `board_size` | integer | 예 | 아니요 | Room에 고정된 보드 크기 |
| `win_length` | integer 또는 null | 예 | 예 | 오목 승리 길이. 오셀로는 `null` |
| `players` | integer | 예 | 아니요 | 현재 구현에서는 플레이어 수가 아니라 전체 멤버 수 |
| `max_players` | integer | 예 | 아니요 | 현재 구현에서는 게임 좌석 수가 아니라 전체 멤버 한도 `99` |
| `player_count` | integer | 예 | 아니요 | 실제 플레이어 수, `0~2` |
| `max_game_players` | integer | 예 | 아니요 | 게임 플레이어 좌석 한도 `2` |
| `members` | integer | 예 | 아니요 | 전체 멤버 수 |
| `max_members` | integer | 예 | 아니요 | 전체 멤버 한도 `99` |
| `observers` | integer | 예 | 아니요 | 관전자 수 |
| `status` | string | 예 | 아니요 | `WAITING`, `PLAYING`, `FINISHED` |
| `turn_time_limit_sec` | integer 또는 null | 예 | 예 | Room의 턴 제한시간 |

`players`와 `max_players`는 이름과 달리 각각 전체 멤버 수와 전체 멤버 한도를 전달한다. 신규 Protocol 이관 시 임의로 `player_count`와 같은 의미로 변경하면 안 된다.

Room 목록은 `room_id` 오름차순으로 정렬된다. `room_list`는 전체 snapshot이며 부분 변경 message가 아니다.

## 6. `create_room`

### 6.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 모두 만족해야 한다.

- 현재 Room에 들어가 있지 않음
- 로그인하여 인증됨
- 정규화 및 중복 검사를 통과한 Room 이름 사용
- 지원되는 게임 종류와 제한시간 사용

조건 검사 순서는 현재 Room 입장 여부, 인증 여부 순이다.

### 6.2 Format

```json
{
  "type": "create_room",
  "room_name": "Friendly Room",
  "game_type": "GOMOKU",
  "turn_time_limit_sec": null
}
```

### 6.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 기본값 | 의미 |
|---|---|---:|---:|---|---|
| `type` | string | 예 | 아니요 | 없음 | `"create_room"` 고정 |
| `room_name` | string | 예 | 아니요 | 없음 | 생성할 Room 이름 |
| `game_type` | string | 아니요 | 아니요 | `"GOMOKU"` | 게임 종류 |
| `turn_time_limit_sec` | integer 또는 null | 아니요 | 예 | `null` | 턴 제한시간 |

`game_type`은 앞뒤 공백 제거와 대문자 변환 후 검증하므로 `" othello "`도 `OTHELLO`로 처리한다.

`turn_time_limit_sec`의 허용값은 다음과 같다.

```text
null, 5, 10, 15, 30, 60
```

Boolean은 integer로 인정하지 않는다. Client가 보낸 `room_id`, `board_size`, `win_length`, `starting_color` 및 기타 추가 필드는 무시한다. 보드 설정과 선공은 Server가 게임 종류에 따라 결정한다.

### 6.4 생성 결과와 초기 역할

Server는 Room ID를 생성하고 요청 연결을 새 Room에 `OBSERVER`로 추가한다. 생성 성공이 모두 완료된 뒤에만 Room을 목록에 공개한다.

성공 시 session은 해당 Room에 들어간 상태가 된다.

### 6.5 성공 메시지 순서

요청 Client:

```text
room_created
→ joined
→ game_state
→ room_members
```

Room에 생성자 한 명만 있으므로 최초 `room_members`도 생성자에게만 전달된다.

이후 현재 Lobby의 모든 Client에게 갱신된 `room_list`를 전송한다. 생성자는 이미 Room 안으로 이동했으므로 이 Lobby broadcast 대상에 포함되지 않는다.

## 7. `room_created`

### 7.1 방향

```text
Server → Room 생성을 요청한 Client
```

### 7.2 Format

```json
{
  "type": "room_created",
  "room_id": "room_001",
  "room_name": "Friendly Room",
  "game_type": "GOMOKU"
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"room_created"` 고정 |
| `room_id` | string | 예 | 아니요 | 생성된 Room ID |
| `room_name` | string | 예 | 아니요 | 정규화된 Room 이름 |
| `game_type` | string | 예 | 아니요 | 생성된 Room의 게임 종류 |

`room_created`는 입장 handshake를 대체하지 않는다. 생성 요청 Client도 이어지는 `joined`를 받는다.

## 8. `join_room`

### 8.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 모두 만족해야 한다.

- 현재 Room에 들어가 있지 않음
- 로그인하여 인증됨
- `room_id`가 존재하는 Room을 가리킴
- Room 전체 멤버 수가 99명 미만

조건 검사 순서는 현재 Room 입장 여부, 인증 여부, Room 존재 및 정원 순이다.

### 8.2 Format

```json
{
  "type": "join_room",
  "room_id": "room_001"
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"join_room"` 고정 |
| `room_id` | string | 예 | 아니요 | 입장할 Room ID |

`room_id`는 앞뒤 공백을 제거한 결과가 비어 있지 않아야 한다. 추가 필드는 무시한다.

### 8.3 성공 메시지 순서

입장 Client:

```text
joined
→ game_state
→ room_members
```

기존 Room 멤버:

```text
room_members
```

`room_members`는 입장 Client를 포함한 Room 전체에 broadcast되므로 입장 Client도 받는다.

이후 현재 Lobby의 모든 Client에게 갱신된 `room_list`를 전송한다. 입장 Client는 이미 Room 안으로 이동했으므로 이 Lobby broadcast 대상에 포함되지 않는다.

## 9. `joined`

### 9.1 방향

```text
Server → Room에 새로 들어간 Client
```

Room 생성 후 자동 입장과 기존 Room 입장 모두에서 전송한다.

### 9.2 Format

```json
{
  "type": "joined",
  "room_id": "room_001",
  "room_name": "Friendly Room",
  "your_role": "OBSERVER",
  "your_color": null,
  "game_type": "GOMOKU",
  "board_size": 15,
  "win_length": 5,
  "starting_color": "WHITE",
  "turn_time_limit_sec": null
}
```

### 9.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"joined"` 고정 |
| `room_id` | string | 예 | 아니요 | 입장한 Room ID |
| `room_name` | string | 예 | 아니요 | Room 표시 이름 |
| `your_role` | string | 예 | 아니요 | 입장 시 항상 `OBSERVER` |
| `your_color` | null | 예 | 예 | 관전자는 돌 색상이 없으므로 항상 `null` |
`game_type`, `board_size`, `win_length`, `starting_color`, `turn_time_limit_sec`는 입장한 Room의 게임 설정이다. 필드별 타입과 의미는 Game Protocol에서 정의한다. 이 절의 JSON에는 `joined` 전체 wire format을 보존하기 위해 표시되어 있다.

## 10. `room_members`

### 10.1 방향과 발생 조건

```text
Server → 해당 Room의 모든 플레이어와 관전자
```

다음 동작 후 전체 snapshot을 broadcast한다.

- 멤버 입장
- 멤버 퇴장
- 플레이어 또는 관전자 역할 변경
- 준비 상태 변경

### 10.2 Format

```json
{
  "type": "room_members",
  "players": ["WHITE", "BLACK"],
  "ready_colors": ["WHITE"],
  "player_count": 2,
  "max_players": 2,
  "observer_count": 1,
  "member_count": 3,
  "max_members": 99,
  "player_list": [
    {
      "nickname": "Alice",
      "color": "WHITE",
      "ready": true
    },
    {
      "nickname": "Bob",
      "color": "BLACK",
      "ready": false
    }
  ],
  "observer_list": [
    {
      "nickname": "Carol"
    }
  ]
}
```

### 10.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"room_members"` 고정 |
| `players` | array of string | 예 | 아니요 | 현재 플레이어의 색상 목록 |
| `ready_colors` | array of string | 예 | 아니요 | 현재 준비한 플레이어의 색상 목록 |
| `player_count` | integer | 예 | 아니요 | 현재 플레이어 수 |
| `max_players` | integer | 예 | 아니요 | 플레이어 좌석 한도 `2` |
| `observer_count` | integer | 예 | 아니요 | 현재 관전자 수 |
| `member_count` | integer | 예 | 아니요 | 전체 멤버 수 |
| `max_members` | integer | 예 | 아니요 | 전체 멤버 한도 `99` |
| `player_list` | array of object | 예 | 아니요 | 플레이어 상세 목록 |
| `observer_list` | array of object | 예 | 아니요 | 관전자 상세 목록 |

`player_list` 항목:

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `nickname` | string | 예 | 아니요 | 인증 session의 nickname. session을 찾지 못하면 `"Unknown"` |
| `color` | string | 예 | 아니요 | 플레이어에게 현재 배정된 색상 |
| `ready` | boolean | 예 | 아니요 | 현재 준비 상태 |

`observer_list` 항목:

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `nickname` | string | 예 | 아니요 | 인증 session의 nickname. session을 찾지 못하면 `"Unknown"` |

목록 순서는 Room 멤버의 입장 및 플레이어 배정 순서를 따른다.

## 11. `leave_room`

### 11.1 방향과 사용 조건

```text
Client → Server
```

현재 Room에 들어가 있는 Client만 요청할 수 있다.

### 11.2 Format

```json
{
  "type": "leave_room"
}
```

현재 decoder는 `type` 이외의 추가 필드를 무시한다.

### 11.3 성공 응답 `left_room`

```text
Server → 퇴장을 요청한 Client
```

```json
{
  "type": "left_room",
  "room_id": "room_001"
}
```

퇴장 Client의 session은 응답 전에 Lobby 상태로 변경된다.

### 11.4 퇴장 후 처리

관전자가 퇴장하고 Room에 멤버가 남아 있으면 남은 Room 멤버에게 `room_members`를 전송한다.

플레이어가 퇴장하고 Room에 멤버가 남아 있으면 다음 순서로 전송한다.

```text
player_disconnected
→ game_state
→ room_members
```

플레이어 퇴장 시 진행 중이거나 종료된 기존 round 상태를 버리고 게임을 `WAITING` 상태로 초기화한다. 모든 준비 상태와 진행 중인 무르기 요청도 제거한다.

마지막 멤버가 퇴장하면 Room을 제거하며 Room 내부 후속 message는 없다.

마지막으로 현재 Lobby의 모든 Client에게 `room_list`를 broadcast한다. 명시적으로 퇴장한 Client도 이미 Lobby 상태이므로 이 목록을 받는다.

## 12. 연결 종료에 따른 Room 퇴장

연결이 종료된 session이 Room에 있었다면 명시적 `leave_room`과 같은 Room 제거 절차를 수행한다.

차이점은 연결이 이미 제거됐으므로 종료된 Client에게 `left_room`을 보내지 않는다는 것이다.

남은 Room 멤버에게 보내는 message와 Room 제거 조건은 명시적 퇴장과 동일하다. 이후 현재 Lobby Client에게 `room_list`를 broadcast한다.

## 13. `become_player`

### 13.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 만족해야 한다.

- Room 멤버임
- 현재 역할이 `OBSERVER`
- 게임이 `PLAYING` 상태가 아님
- 비어 있는 플레이어 좌석이 있음

### 13.2 Format

```json
{
  "type": "become_player"
}
```

### 13.3 색상 배정

비어 있는 색상은 Room의 `starting_color`, 반대 색상 순으로 배정한다.

기본 오목 Room에서는 `WHITE`, `BLACK` 순이고 오셀로 Room에서는 `BLACK`, `WHITE` 순이다.

역할 변경 시 기존 플레이어의 모든 준비 상태를 제거한다. 게임이 `FINISHED`였다면 `WAITING` 상태의 새 round로 초기화한다.

### 13.4 성공 메시지 순서

요청 Client:

```text
role_changed
→ room_members
→ game_state
```

Room 전체에는 `room_members`, `game_state`가 broadcast된다. 따라서 요청 Client도 두 message를 받는다.

이후 Lobby Client에게 갱신된 `room_list`를 broadcast한다.

## 14. `become_observer`

### 14.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 만족해야 한다.

- Room 멤버임
- 현재 역할이 `PLAYER`
- 게임이 `PLAYING` 상태가 아님

### 14.2 Format

```json
{
  "type": "become_observer"
}
```

역할 변경 시 기존 플레이어의 모든 준비 상태를 제거한다. 게임이 `FINISHED`였다면 `WAITING` 상태의 새 round로 초기화한다.

### 14.3 성공 메시지 순서

`become_player`와 동일하다.

```text
요청 Client: role_changed
Room 전체: room_members → game_state
Lobby 전체: room_list
```

## 15. `role_changed`

### 15.1 방향

```text
Server → 역할 변경을 요청한 Client
```

### 15.2 플레이어 전환 Format

```json
{
  "type": "role_changed",
  "your_role": "PLAYER",
  "your_color": "WHITE"
}
```

### 15.3 관전자 전환 Format

```json
{
  "type": "role_changed",
  "your_role": "OBSERVER",
  "your_color": null
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"role_changed"` 고정 |
| `your_role` | string | 예 | 아니요 | `PLAYER` 또는 `OBSERVER` |
| `your_color` | string 또는 null | 예 | 예 | 플레이어 색상. 관전자는 `null` |

## 16. `ready`

### 16.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 만족해야 한다.

- Room 안의 플레이어임
- 진행 중인 무르기 요청이 없음
- 플레이어 좌석 2개가 모두 채워짐
- 게임이 `PLAYING` 상태가 아님

### 16.2 Format

```json
{
  "type": "ready"
}
```

현재 decoder는 `type` 이외의 추가 필드를 무시한다.

같은 플레이어가 게임 시작 전에 `ready`를 다시 요청해도 set에 같은 연결 ID를 다시 추가하므로 준비 인원은 증가하지 않는다. 요청 자체는 성공 응답을 다시 발생시킨다.

## 17. `ready_confirmed`

### 17.1 방향

```text
Server → ready를 요청한 Client
```

### 17.2 Format

```json
{
  "type": "ready_confirmed",
  "ready": true
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"ready_confirmed"` 고정 |
| `ready` | boolean | 예 | 아니요 | 현재 구현에서 항상 `true` |

## 18. `player_ready`

### 18.1 방향

```text
Server → ready 요청자를 제외한 Room 플레이어
```

관전자와 요청자에게는 보내지 않는다.

### 18.2 Format

```json
{
  "type": "player_ready",
  "color": "WHITE",
  "ready_count": 1,
  "required": 2
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"player_ready"` 고정 |
| `color` | string | 예 | 아니요 | 준비를 요청한 플레이어의 요청 당시 색상 |
| `ready_count` | integer | 예 | 아니요 | 현재 준비 인원. 게임 시작 요청에서는 `2` |
| `required` | integer | 예 | 아니요 | 필요한 준비 인원 `2` |

## 19. 준비 후 메시지 순서

한 명만 준비된 경우:

```text
요청 Client: ready_confirmed
다른 플레이어: player_ready
Room 전체: room_members
```

두 명이 모두 준비된 경우:

```text
요청 Client: ready_confirmed
다른 플레이어: player_ready
Room 전체: room_members
Room의 각 멤버: 개인화된 game_start
Room 전체: game_state
Lobby 전체: room_list
```

두 번째 준비로 게임이 시작되면 Server 내부 준비 목록을 먼저 비운다. 따라서 이때 broadcast되는 `room_members.ready_colors`와 각 `player_list[].ready`는 비어 있거나 `false`다. 준비 완료 사실은 직전에 전송된 `ready_confirmed`와 `player_ready`로 전달된다.

round 시작 시의 색상 재배정, `game_start`와 `game_state`의 상세 format은 Game Protocol에서 정의한다.

## 20. Room 관련 오류

Room 관련 오류는 요청 Client에게만 전송하고 Room이나 Lobby에 broadcast하지 않는다.

공통 오류 format과 현재 message는 Error Protocol에서 정의한다. 이 절은 Room 기능에서 각 code가 발생하는 조건만 정의한다.

| Code | 발생 조건 |
|---|---|
| `AUTHENTICATION_REQUIRED` | 인증하지 않고 Room 생성 또는 입장 요청 |
| `ALREADY_IN_ROOM` | 이미 Room에 있는 session이 Room 생성 또는 입장 요청 |
| `INVALID_ROOM_NAME` | Room 이름 타입, 길이 또는 문자 검증 실패 |
| `ROOM_NAME_TAKEN` | `casefold()` 기준 중복 Room 이름 |
| `INVALID_GAME_TYPE` | 지원하지 않는 게임 종류 또는 string이 아닌 값 |
| `INVALID_TURN_TIME_LIMIT` | 지원하지 않는 제한시간 또는 boolean 포함 비정수 값 |
| `CREATE_ROOM_FAILED` | Room 생성 중 예상하지 못한 예외 |
| `ROOM_NOT_FOUND` | 존재하지 않는 Room ID로 입장 요청 |
| `ROOM_FULL` | 전체 멤버가 99명인 Room에 입장 요청 |
| `NOT_IN_ROOM` | Room 밖에서 퇴장, 역할 변경 또는 준비 요청 |
| `PLAYER_REQUIRED` | 관전자가 준비 요청 |
| `PLAYER_SLOTS_FULL` | 플레이어 좌석이 모두 찬 상태에서 플레이어 전환 요청 |
| `ALREADY_PLAYER` | 플레이어가 다시 플레이어 전환 요청 |
| `ALREADY_OBSERVER` | 관전자가 다시 관전자 전환 요청 |
| `ROLE_CHANGE_NOT_AVAILABLE` | `PLAYING` 중 역할 변경 요청 |
| `READY_REQUIRES_TWO_PLAYERS` | 플레이어가 2명 미만인 상태에서 준비 요청 |
| `READY_NOT_AVAILABLE` | `PLAYING` 중 준비 요청 |
| `UNDO_PENDING` | 진행 중인 무르기 요청이 있는 상태에서 준비 요청 |

## 21. 현재 선언됐지만 전송되지 않는 메시지

`player_joined` Server message type과 builder가 기존 protocol 코드에 선언되어 있다.

```json
{
  "type": "player_joined",
  "color": "WHITE"
}
```

하지만 현재 실행 경로는 Room 입장 시 모든 멤버를 관전자로 추가하며 `player_joined`를 호출하지 않는다. 현재 실제 입장 통지는 `room_members` snapshot으로 수행한다.

따라서 신규 Protocol 이관 시 `player_joined`를 활성 메시지로 간주해 임의로 전송하면 안 된다.

## 22. 이관 시 보존할 계약

신규 Room Protocol 구현은 다음 동작을 보존해야 한다.

- Room 생성자와 일반 입장자는 모두 `OBSERVER`로 시작한다.
- Room ID는 Server가 생성하며 제거된 ID를 재사용하지 않는다.
- Room 이름은 NFKC, trim, 길이 및 금지 category 검증 후 `casefold()`로 중복을 판단한다.
- 전체 Room 멤버 한도는 99명이고 플레이어 좌석은 2개다.
- `room_list`는 `room_id` 순서의 전체 snapshot이다.
- `room_list.players`와 `max_players`의 현재 의미를 임의로 변경하지 않는다.
- `create_room.game_type`은 누락 시 `GOMOKU`이며 입력 문자열은 trim 후 대문자로 변환한다.
- Client가 보낸 보드 설정과 Room ID를 Room 생성 설정으로 사용하지 않는다.
- 생성 성공 시 `room_created` 다음에도 독립적인 입장 handshake를 보낸다.
- `joined`는 항상 `OBSERVER`, `your_color: null`로 시작한다.
- 역할 변경은 `PLAYING` 중 허용하지 않으며 모든 준비 상태를 제거한다.
- 준비는 플레이어 두 명이 모두 존재하고 게임이 진행 중이지 않을 때만 허용한다.
- 두 플레이어가 준비하면 개인화된 `game_start`를 각 Room 멤버에게 전송한다.
- 플레이어 퇴장 시 round, 준비 상태, 무르기 상태와 turn timer를 초기화한다.
- 마지막 멤버가 나가면 Room을 제거한다.
- `player_joined`는 현재 선언돼 있지만 실행 경로에서 전송하지 않는다.
