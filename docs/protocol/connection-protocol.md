# Connection Protocol

## 1. 범위

이 문서는 현재 Server WebSocket 연결 프로토콜을 정의한다.

포함 범위는 다음과 같다.

- WebSocket endpoint와 연결 수립
- 연결 직후 Server가 보내는 초기 메시지
- 수신 가능한 WebSocket frame
- 공통 client message 해석 실패
- `ping` / `pong`
- 연결 종료와 Server 내부 정리

Room 목록의 상세 format, 계정 인증, Room 입장 및 게임 메시지는 각 기능별 프로토콜 문서에서 정의한다.

현재 계약을 확인한 실행 코드의 기준 파일은 다음과 같다.

- `server/app/main.py`
- `server/app/connection.py`
- `server/app/protocol.py`
- `server/app/config.py`
- `server/app/game_type.py`

테스트 코드는 분석 기준에서 제외했다.

## 2. 전송 형식

Server와 Client가 교환하는 application message는 JSON object이다. 모든 message는 문자열 `type` 필드를 가진다.

Server는 WebSocket의 JSON 전송 기능을 사용하여 JSON object를 전송한다.

Client가 보낸 frame은 다음과 같이 처리된다.

| Frame | 처리 |
|---|---|
| Text frame | 문자열을 protocol decoder로 전달한다. |
| UTF-8로 해석 가능한 binary frame | UTF-8 문자열로 decode한 후 protocol decoder로 전달한다. |
| UTF-8로 해석할 수 없는 binary frame | 요청 Client에게 `INVALID_MESSAGE` 오류를 보낸다. |
| Text와 binary payload가 모두 없는 수신 event | 요청 Client에게 `INVALID_MESSAGE` 오류를 보낸다. |
| WebSocket disconnect event | message로 처리하지 않고 연결 종료 절차를 시작한다. |

실제 구현은 UTF-8 binary frame도 허용한다. 거부 시 사용하는 오류 code와 message는 Error Protocol에서 정의한다.

## 3. 연결 수립

### 3.1 Endpoint

```text
/ws
```

Client는 `/ws` endpoint로 WebSocket 연결을 요청한다.

### 3.2 Server 처리 순서

Server는 다음 순서로 연결을 처리한다.

```text
WebSocket accept
→ ClientSession 생성 및 ConnectionManager 등록
→ connected 전송
→ room_list 전송
→ Client message 수신 loop 시작
```

새로운 `ClientSession`에는 Server가 생성한 32자리 소문자 hexadecimal UUID 문자열이 `connection_id`로 할당된다. 이 식별자는 Server 내부에서만 사용하며 `connected` message에는 포함되지 않는다.

연결 직후 session의 Room 상태는 Room Protocol에서 정의한다.

## 4. `connected`

### 4.1 방향과 발생 조건

```text
Server → 연결된 Client
```

WebSocket을 accept하고 session을 등록한 직후 한 번 전송한다. 이 시점의 Client는 Lobby 상태다.

### 4.2 Format

기본 Server 설정을 사용하는 경우의 format은 다음과 같다.

```json
{
  "type": "connected",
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
  },
  "account_creation_supported": true,
  "login_supported": true,
  "game_type": "GOMOKU",
  "board_size": 15,
  "win_length": 5,
  "starting_color": "WHITE",
  "turn_time_limit_sec": null
}
```

### 4.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"connected"` 고정 |

`game_type`, `board_size`, `win_length`, `starting_color`, `turn_time_limit_sec`의 계약은 Game Protocol에서 정의한다. 이 절의 JSON에는 `connected` 전체 wire format을 보존하기 위해 해당 필드가 표시되어 있다.

`account_creation_supported`와 `login_supported`의 계약은 Account Protocol에서 정의한다. 이 절의 JSON에는 `connected` 전체 wire format을 보존하기 위해 해당 필드가 표시되어 있다.

`supported_game_types`와 `room_creation_options`의 계약은 Room Protocol에서 정의한다. 이 절의 JSON에는 `connected` 전체 wire format을 보존하기 위해 해당 필드가 표시되어 있다.

## 5. 초기 `room_list`

Server는 `connected` 전송을 시도한 다음 동일 Client에게 현재 Room 목록 snapshot인 `room_list`를 전송한다.

```text
connected
→ room_list
```

두 message 사이에 Client 요청을 기다리지 않는다. 발생 조건과 상세 format은 Room Protocol에서 정의한다.

## 6. Client message 공통 해석

수신 문자열은 다음 순서로 해석한다.

```text
JSON decode
→ 최상위 JSON object 확인
→ 문자열 type 필드 확인
→ 알려진 Client message type 확인
→ 기능별 Command decode
```

`type` 값은 소문자 wire value와 정확히 일치해야 한다. 공백 제거 또는 대소문자 정규화는 수행하지 않는다.

기능별 decoder는 자신이 사용하는 필드만 읽는다. 현재 구현은 사용하지 않는 추가 필드의 존재를 공통 단계에서 거부하지 않는다.

### 6.1 JSON이 아닌 문자열

`INVALID_MESSAGE`를 요청 Client에게 전송한다.

### 6.2 최상위 값이 object가 아닌 경우

`INVALID_MESSAGE`를 요청 Client에게 전송한다.

### 6.3 문자열 `type`이 없는 경우

`INVALID_MESSAGE`를 요청 Client에게 전송한다. `type`이 존재하지만 string이 아닌 경우에도 같은 code를 반환한다.

### 6.4 알 수 없는 message type

`UNKNOWN_MESSAGE_TYPE`을 요청 Client에게 전송한다.

오류는 해당 요청을 보낸 Client에게만 전송하며 다른 연결이나 Room에는 전달하지 않는다. 오류가 발생해도 해당 WebSocket의 message loop는 계속된다.

### 6.5 지원하지 않는 frame

UTF-8로 decode할 수 없는 binary frame 또는 application payload가 없는 frame에는 `INVALID_MESSAGE`를 반환한다.

위 오류 code의 전체 format과 조건별 현재 message는 Error Protocol에서 정의한다.

## 7. `ping`

### 7.1 방향

```text
Client → Server
```

### 7.2 Format

```json
{
  "type": "ping"
}
```

### 7.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"ping"` 고정 |

현재 decoder는 `type` 이외의 추가 필드를 거부하지 않고 무시한다. `ping`에는 인증 또는 Room 상태 조건이 없다.

## 8. `pong`

### 8.1 방향과 발생 조건

```text
Server → ping을 보낸 Client
```

유효한 `ping`을 받을 때마다 한 번 전송한다. 다른 연결에는 broadcast하지 않는다.

### 8.2 Format

```json
{
  "type": "pong"
}
```

### 8.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"pong"` 고정 |

현재 `ping`과 `pong`에는 timestamp, sequence 또는 Client payload echo가 없다.

## 9. 연결 종료

WebSocket disconnect event가 수신되면 Server는 별도의 protocol command로 해석하지 않고 연결 종료 절차를 실행한다.

연결 종료 session이 Room에 속해 있었다면 Room 퇴장 절차가 이어진다. 해당 상태 변경과 후속 message는 Room Protocol에서 정의한다.

Server가 outbound message를 전송할 때 socket이 이미 종료됐거나 전송 중 연결 오류가 발생하면 해당 session을 ConnectionManager에서 제거한다. 이 저수준 제거 과정은 Room을 직접 수정하지 않는다. endpoint의 수신 loop가 disconnect를 감지한 뒤 정상 연결 종료 절차에서 Room 정리를 수행한다.

현재 Server는 연결이 닫힌 Client에게 별도의 `disconnected` JSON message를 보내지 않는다.

## 10. 이관 시 보존할 계약

신규 Protocol 구현은 다음 동작을 보존해야 한다.

- WebSocket endpoint는 `/ws`다.
- 연결 직후 `connected`, `room_list` 순으로 전송한다.
- `connected`의 필드 이름, 타입 및 nullable 조건을 유지한다.
- 수신 message의 최상위 값은 JSON object여야 한다.
- `type`은 필수 string이며 wire value는 대소문자를 구분한다.
- 알 수 없는 `type`은 `UNKNOWN_MESSAGE_TYPE`으로 거부한다.
- UTF-8 binary frame은 현재와 같이 문자열로 decode하여 처리한다.
- 유효하지 않은 frame 및 message 오류는 요청 Client에게만 전송한다.
- 한 message의 해석 오류가 연결의 수신 loop를 종료하지 않는다.
- `ping`은 인증 및 Room 상태와 무관하게 `pong`으로 응답한다.
- `pong`은 요청 Client에게만 전송한다.
- 연결 종료 자체를 나타내는 별도 JSON message는 없다.
