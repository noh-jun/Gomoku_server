# Error Protocol

## 1. 범위

이 문서는 현재 Server가 WebSocket 요청 실패를 Client에 전달하는 공통 wire protocol을 정의한다.

포함 범위는 다음과 같다.

- 공통 `error` message format
- 오류의 전송 대상과 연결 유지 동작
- 현재 실행 경로에서 전송되는 오류 code
- code별 현재 message와 가변 message
- 추가 필드를 가지는 오류
- 선언과 실제 전송 경로의 불일치

각 오류가 발생하는 기능 조건의 상세 설명은 Connection, Account, Room, Game, Chat Protocol에서 정의한다.

현재 계약을 확인한 실행 코드의 기준 파일은 다음과 같다.

- `server/app/main.py`
- `server/app/protocol.py`
- `server/app/errors.py`
- `server/app/account.py`
- `server/app/nickname.py`
- `server/app/room_name.py`
- `server/app/chat.py`
- `server/app/room.py`
- `server/app/game.py`
- `server/app/othello.py`
- `server/app/room_manager.py`

테스트 코드는 분석 기준에서 제외했다.

## 2. 공통 `error` Format

```text
Server → 실패한 요청을 보낸 Client
```

```json
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "Human readable message."
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"error"` 고정 |
| `code` | string | 예 | 아니요 | Client가 분기 처리할 안정적인 오류 식별자 |
| `message` | string | 예 | 아니요 | 현재 Server가 생성한 영문 설명 |

Client 동작은 `message` 문구가 아니라 `code`를 기준으로 분기해야 한다. 같은 code라도 입력 형태나 상태에 따라 `message`가 달라지는 경우가 있다.

오류는 원칙적으로 요청 Client에게만 전송한다. 다른 연결, Room 또는 Lobby에 오류 자체를 broadcast하지 않는다. 오류가 발생해도 WebSocket message loop는 계속되며 Server가 해당 오류 때문에 연결을 닫지 않는다.

## 3. Protocol 및 연결 오류

| Code | 현재 message | 발생 구분 |
|---|---|---|
| `INVALID_MESSAGE` | `Message is not valid JSON.` | JSON decode 실패 |
| `INVALID_MESSAGE` | `Message must be a JSON object.` | 최상위 JSON 값이 object가 아님 |
| `INVALID_MESSAGE` | `Message is missing a string 'type' field.` | 문자열 `type` 없음 |
| `INVALID_MESSAGE` | `Only UTF-8 text frames are supported.` | binary payload를 UTF-8로 해석할 수 없거나 application payload 없음 |
| `INVALID_MESSAGE` | `A 'join_room' message requires a non-empty 'room_id'.` | `join_room.room_id` 형식 오류 |
| `INVALID_MESSAGE` | `An 'undo_response' message requires a boolean 'accepted' field.` | `undo_response.accepted` 형식 오류 |
| `UNKNOWN_MESSAGE_TYPE` | `Unknown message type: '<value>'.` | 알려지지 않은 문자열 `type` |

`UNKNOWN_MESSAGE_TYPE.message`에는 Python `repr()` 형식의 수신 type 값이 들어간다.

## 4. Account 오류

### 4.1 상태 및 처리 오류

| Code | 현재 message |
|---|---|
| `ALREADY_AUTHENTICATED` | `This connection is already authenticated.` |
| `ACCOUNT_OPERATION_NOT_AVAILABLE` | `Account operations are not available inside a room.` |
| `ACCOUNT_REQUEST_PENDING` | `Another account request is already in progress.` |
| `AUTHENTICATION_REQUIRED` | `Log in before entering a room.` |
| `ACCOUNT_ID_TAKEN` | `The account ID is already in use.` |
| `INVALID_CREDENTIALS` | `The account ID or password is incorrect.` |
| `ACCOUNT_CREATE_FAILED` | `The account could not be created.` |
| `LOGIN_FAILED` | `Login could not be completed.` |

`ACCOUNT_CREATE_FAILED`와 `LOGIN_FAILED`는 handler가 예상하지 못한 예외를 catch했을 때 사용하는 fallback code다.

### 4.2 Account ID 입력 오류

| Code | 현재 message |
|---|---|
| `ACCOUNT_ID_MISSING` | `'account_id' is required.` |
| `ACCOUNT_ID_NOT_STRING` | 계정 생성: `The account ID must be a string.` / 로그인: `'account_id' must be a string.` |
| `ACCOUNT_ID_EMPTY` | `The account ID must not be empty.` |
| `ACCOUNT_ID_TOO_SHORT` | `The account ID must contain at least 4 letters.` |
| `ACCOUNT_ID_TOO_LONG` | `The account ID must contain at most 20 letters.` |
| `ACCOUNT_ID_INVALID_CHARACTER` | `The account ID may contain ASCII letters only.` |

로그인에서 Account ID가 string이지만 값 규칙을 위반한 경우에는 세부 code 대신 `INVALID_CREDENTIALS`를 사용한다.

### 4.3 Password 입력 오류

| Code | 현재 message |
|---|---|
| `PASSWORD_MISSING` | `'password' is required.` |
| `PASSWORD_NOT_STRING` | 계정 생성: `The password must be a string.` / 로그인: `'password' must be a string.` |
| `PASSWORD_TOO_SHORT` | `The password must contain at least 4 characters.` |
| `PASSWORD_TOO_LONG` | `The password must contain at most 20 characters.` |
| `PASSWORD_WHITESPACE_NOT_ALLOWED` | `The password must not contain whitespace.` |

로그인에서 Password가 string이지만 값 규칙을 위반한 경우에는 세부 code 대신 `INVALID_CREDENTIALS`를 사용한다.

### 4.4 Nickname 입력 오류

| Code | 현재 message |
|---|---|
| `NICKNAME_MISSING` | `'nickname' is required.` |
| `NICKNAME_NOT_STRING` | `The nickname must be a string.` |
| `NICKNAME_EMPTY` | `The nickname must not be empty.` |
| `NICKNAME_TOO_LONG` | `The nickname must contain at most 20 characters.` |
| `NICKNAME_INVALID_CHARACTER` | `The nickname contains a forbidden character.` |

## 5. Room 오류

| Code | 현재 message |
|---|---|
| `ROOM_FULL` | `This room already has 99 members.` |
| `ROOM_NOT_FOUND` | `The requested room does not exist.` |
| `NOT_IN_ROOM` | `You are not currently in a room.` |
| `ALREADY_IN_ROOM` | `Leave the current room before joining another room.` |
| `ROOM_NAME_TAKEN` | `A room with that name already exists.` |
| `INVALID_GAME_TYPE` | `'game_type' must be GOMOKU or OTHELLO.` |
| `INVALID_TURN_TIME_LIMIT` | `'turn_time_limit_sec' must be 5, 10, 15, 30, 60, or null.` |
| `CREATE_ROOM_FAILED` | `The room could not be created.` |
| `PLAYER_REQUIRED` | `This operation is available only to a player.` |
| `PLAYER_SLOTS_FULL` | `Both player slots are already occupied.` |
| `ALREADY_PLAYER` | `This member is already a player.` |
| `ALREADY_OBSERVER` | `This member is already an observer.` |
| `ROLE_CHANGE_NOT_AVAILABLE` | `Player roles cannot be changed while a game is in progress.` |
| `READY_NOT_AVAILABLE` | `Ready is available only before or between games.` |
| `READY_REQUIRES_TWO_PLAYERS` | `Ready requires two connected players.` |

`INVALID_ROOM_NAME`은 실패 조건에 따라 다음 message 중 하나를 사용한다.

| 현재 message | 조건 |
|---|---|
| `room_name must be a string.` | string이 아님 |
| `room_name must contain 1 to 30 Unicode characters.` | NFKC 및 trim 후 길이가 범위 밖 |
| `room_name must not contain control or line-separator characters.` | 금지 Unicode category 포함 |

`CREATE_ROOM_FAILED`는 Room 생성 handler의 예상하지 못한 예외에 사용하는 fallback code다.

## 6. Game 오류

### 6.1 고정 message

| Code | 현재 기본 message |
|---|---|
| `POSITION_OCCUPIED` | `This position is already occupied.` |
| `GAME_ALREADY_FINISHED` | `The game is already finished.` |
| `TURN_EXPIRED` | `The turn time limit expired before this move arrived.` |
| `UNDO_NOT_AVAILABLE` | `There is no move available to undo.` |
| `UNDO_ALREADY_PENDING` | `An undo request is already pending.` |
| `UNDO_PENDING` | `Moves and ready are paused while an undo request is pending.` |
| `NOT_UNDO_RESPONDER` | `Only the other player may answer this undo request.` |
| `UNSUPPORTED_GAME_OPERATION` | `This operation is not supported for the current game.` |
| `RESIGN_NOT_AVAILABLE` | `Resignation is available only during a game.` |

### 6.2 가변 message

| Code | 현재 message와 변형 |
|---|---|
| `INVALID_MOVE` | 좌표 decode: `A 'move' message requires integer 'x' and 'y' fields.` / engine 기본: `Move coordinates must be integers.` / 오셀로 비합법점: `An Othello move must flip at least one stone.` |
| `OUT_OF_RANGE` | 오목: `Coordinates must be within 0..<board_size - 1>.` / 오셀로: `Coordinates must be within 0..7.` |
| `NOT_YOUR_TURN` | `It is the turn of <COLOR>.` |
| `GAME_NOT_STARTED` | 기본: `The game has not started yet.` / 두 번째 플레이어 대기: `Waiting for the second player.` |
| `UNDO_NOT_AVAILABLE` | 기본 message 외에 현재 게임 상태, 연결 또는 변경 여부를 설명하는 변형이 있음 |
| `UNSUPPORTED_GAME_OPERATION` | 오셀로 무르기: `Undo is supported only for Gomoku.` |

기권은 진행 중이 아닐 때 Room 계층에서 `RESIGN_NOT_AVAILABLE`을 사용한다. Engine 자체의 기권 검증 message인 `Resignation requires a game in progress.`는 현재 정상 handler 경로에서는 그보다 먼저 차단된다.

### 6.3 `FORBIDDEN_MOVE` 확장 Format

오목 금수 오류는 공통 세 필드 외에 금수 종류와 거절 좌표를 포함한다.

```json
{
  "type": "error",
  "code": "FORBIDDEN_MOVE",
  "message": "Double-three is forbidden for WHITE.",
  "forbidden_type": "double_three",
  "x": 7,
  "y": 7
}
```

| 추가 필드 | 타입 | Nullable | 의미 |
|---|---|---:|---|
| `forbidden_type` | string | 아니요 | `double_three`, `double_four`, `overline` 중 하나 |
| `x`, `y` | integer | 아니요 | 거절된 착수 좌표 |

`message`는 `<금수 영문 label> is forbidden for <COLOR>.` 형식이다. 이 오류는 보드와 차례를 변경하지 않고 착수 요청자에게만 전송한다.

## 7. Chat 오류

| Code | 현재 message |
|---|---|
| `CHAT_NOT_AVAILABLE` | `Chat is only available to authenticated members inside a room.` |
| `CHAT_RATE_LIMITED` | `Too many chat messages; wait a moment and try again.` |

`CHAT_TEXT_INVALID`은 실패 조건에 따라 다음 message 중 하나를 사용한다.

| 현재 message | 조건 |
|---|---|
| `A 'chat' message requires a 'text' field.` | `text` 필드 누락 |
| `Chat text must be a string.` | `text`가 string이 아님 |
| `Chat text must contain 1 to 200 characters.` | trim 후 길이가 범위 밖 |
| `Chat text must not contain control or line separator characters.` | 금지 Unicode category 포함 |

## 8. 오류 처리와 상태 변경

Protocol parsing 오류와 일반 domain 검증 오류는 해당 요청을 적용하지 않는다. 다만 다음 예외적인 선행 상태 변경이 있다.

- `move`, `undo_request`, `resign` 처리 시 deadline 만료가 발견되면 timeout 동작과 Room broadcast를 먼저 적용한 뒤 요청자에게 `TURN_EXPIRED`를 보낸다.
- 존재하지 않는 Room ID를 session이 계속 참조하다 `NOT_IN_ROOM`이 발생하면 helper가 session을 Lobby 상태로 복구한다.
- 계정 요청 처리 중 발생한 오류는 `account_request_pending`을 `false`로 복구한다.

따라서 `error` 수신이 항상 Server 상태가 전혀 변하지 않았다는 의미는 아니다. 기능별 선행 동작은 해당 기능 문서를 함께 따라야 한다.

## 9. 선언과 실행 경로의 차이

현재 코드에는 다음 불일치가 있다.

- `RESIGN_NOT_AVAILABLE`은 `errors.py`의 domain error code이며 실제 handler에서 전송될 수 있지만 `protocol.ErrorCode` enum에는 선언되어 있지 않다. 공통 builder가 문자열 code도 허용하므로 wire 전송은 가능하다.
- `UNSUPPORTED_GAME_OPTION`은 `protocol.ErrorCode` enum에 선언되어 있지만 현재 실행 경로에서 이 code를 생성하는 곳은 없다.
- `INVALID_NICKNAME`, `INVALID_ACCOUNT_ID`, `INVALID_PASSWORD`는 `errors.py`의 기반 error class에 code가 있으나 현재 직접 raise되지 않고 `protocol.ErrorCode`에도 없다. 실행 경로는 각각 더 구체적인 하위 code를 사용한다.

신규 Protocol 이관 시 선언 목록만 기준으로 삼지 말고 실제 전송 여부를 함께 보존하거나, 불일치를 의도적으로 정리한다면 wire 계약 변경으로 관리해야 한다.

## 10. 이관 시 보존할 계약

- 모든 일반 오류에 `type`, `code`, `message`를 포함한다.
- Client의 분기 기준으로 안정적인 `code`를 제공한다.
- 같은 code에 여러 message가 존재할 수 있음을 유지한다.
- 오류는 요청자에게만 보내고 해당 오류만으로 WebSocket을 종료하지 않는다.
- `FORBIDDEN_MOVE`의 추가 필드와 상태 불변성을 유지한다.
- 예상하지 못한 계정 생성, 로그인, Room 생성 실패를 각각 전용 fallback code로 변환한다.
- timeout을 먼저 적용한 뒤 `TURN_EXPIRED`를 보내는 순서를 유지한다.
- 선언됐지만 미사용인 code를 신규 구현에서 임의로 활성화하지 않는다.
