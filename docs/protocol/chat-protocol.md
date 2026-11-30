# Chat Protocol

## 1. 범위

이 문서는 현재 Server의 Room 채팅 wire protocol을 정의한다.

포함 범위는 다음과 같다.

- 채팅 요청 형식
- 채팅 text 정규화와 검증
- 채팅 사용 조건과 rate limit
- Room broadcast 형식과 수신 범위
- 채팅 관련 오류 발생 조건

공통 오류 message 형식과 오류별 문자열은 Error Protocol에서 정의한다.

현재 계약을 확인한 실행 코드의 기준 파일은 다음과 같다.

- `server/app/main.py`
- `server/app/protocol.py`
- `server/app/chat.py`
- `server/app/connection.py`
- `server/app/errors.py`

테스트 코드는 분석 기준에서 제외했다.

## 2. 채팅 사용 조건

채팅을 보내려는 Client는 다음 조건을 모두 만족해야 한다.

- 로그인하여 인증된 WebSocket session이다.
- 현재 존재하는 Room의 멤버다.
- 해당 연결의 채팅 rate limit을 초과하지 않았다.

플레이어와 관전자 모두 같은 조건으로 채팅을 사용할 수 있다. 게임 상태가 `WAITING`, `PLAYING`, `FINISHED` 중 무엇인지와는 무관하다.

인증되지 않았거나 Room 밖인 경우는 Client에 구체적인 상태를 구분해 알리지 않고 모두 `CHAT_NOT_AVAILABLE`로 처리한다. session에 `room_id`가 있지만 해당 Room이 이미 사라진 경우에도 동일하다.

## 3. 채팅 요청 `chat`

### 3.1 방향

```text
Client → Server
```

### 3.2 Format

```json
{
  "type": "chat",
  "text": "안녕하세요"
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"chat"` 고정 |
| `text` | string | 예 | 아니요 | 전송할 채팅 문자열 |

현재 decoder는 `type`과 `text` 이외의 추가 필드를 무시한다.

## 4. Text 정규화와 검증

Server는 `text`에 다음 처리를 순서대로 적용한다.

```text
string 타입 확인
→ 앞뒤 whitespace 제거
→ 길이 확인
→ 금지 Unicode category 확인
```

검증 계약은 다음과 같다.

| 항목 | 계약 |
|---|---|
| 입력 타입 | string |
| 허용 길이 | trim 후 1~200 Unicode code point |
| 앞뒤 whitespace | 제거 |
| 내부 whitespace | 보존 |
| Unicode 정규화 | 수행하지 않음 |
| 금지 category | `Cc`, `Cs`, `Zl`, `Zp` |

금지 category의 의미는 다음과 같다.

| Category | 의미 |
|---|---|
| `Cc` | 제어 문자 |
| `Cs` | surrogate |
| `Zl` | line separator |
| `Zp` | paragraph separator |

Nickname이나 Room 이름과 달리 NFKC 정규화를 수행하지 않는다. 따라서 허용된 문자의 원래 Unicode 표현은 유지된다. broadcast되는 `text`에는 앞뒤 whitespace가 제거된 값이 들어간다.

## 5. Rate limit

Server는 WebSocket 연결별로 채팅 전송 시각을 monotonic clock으로 기록한다.

현재 제한은 다음과 같다.

```text
1초 rolling window당 최대 2개
```

새 요청을 처리할 때 현재 시각에서 1초 이상 지난 기록을 먼저 제거한다. 남은 기록이 이미 2개이면 요청을 `CHAT_RATE_LIMITED`로 거절한다. 성공 가능한 요청만 현재 window에 기록된다.

이 제한은 다음 특성을 가진다.

- 계정이 아니라 WebSocket 연결 단위다.
- Room별 제한이 아니다.
- Server 재연결 시 새 session과 함께 기록이 초기화된다.
- 거절된 요청은 broadcast하지 않는다.
- 별도의 재시도 가능 시각이나 남은 quota는 wire로 보내지 않는다.

## 6. 채팅 전달 `chat_message`

### 6.1 방향과 수신 범위

```text
Server → 송신자가 속한 Room의 모든 멤버
```

플레이어와 관전자가 모두 수신하며 요청자도 포함한다. 요청자에게 돌아오는 `chat_message`가 현재 유일한 성공 확인이다.

### 6.2 Format

```json
{
  "type": "chat_message",
  "nickname": "Alice",
  "text": "안녕하세요",
  "sent_at_unix_ms": 1789320000000
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"chat_message"` 고정 |
| `nickname` | string | 예 | 아니요 | 송신 session에 인증된 Account nickname |
| `text` | string | 예 | 아니요 | 검증과 trim을 통과한 채팅 text |
| `sent_at_unix_ms` | integer | 예 | 아니요 | Server가 broadcast 직전에 계산한 Unix epoch milliseconds |

Client가 보낸 nickname이나 timestamp는 사용하지 않는다. `nickname`은 인증 session에서 가져오고 `sent_at_unix_ms`는 Server wall clock으로 생성한다.

## 7. 처리 및 전송 순서

```text
chat 수신
→ text decode 및 검증
→ Room 존재와 인증 상태 확인
→ 연결별 rate limit 확인
→ Server timestamp 생성
→ Room 전체에 chat_message broadcast
```

채팅은 Server에 저장하지 않는다. 채팅 history 조회, 재전송, message ID, 전달 확인, 삭제 protocol도 없다. 따라서 나중에 Room에 입장한 Client는 이전 채팅을 받지 않는다.

## 8. 채팅 관련 오류

채팅 오류는 요청 Client에게만 전송하며 Room에 broadcast하지 않는다. 오류 code와 현재 message는 Error Protocol에서 정의한다.

| Code | 발생 조건 |
|---|---|
| `CHAT_TEXT_INVALID` | `text` 누락, non-string, trim 후 1~200자 범위 위반 또는 금지 Unicode category 포함 |
| `CHAT_NOT_AVAILABLE` | 인증되지 않았거나 현재 유효한 Room의 멤버가 아님 |
| `CHAT_RATE_LIMITED` | 연결별 1초 rolling window에 이미 2건이 존재함 |

조건 검사는 protocol parsing과 handler에서 나뉜다. `text` 자체가 잘못되면 Room 또는 인증 상태보다 먼저 `CHAT_TEXT_INVALID`가 발생한다. 유효한 text에 대해서는 Room/인증 조건을 확인한 뒤 rate limit을 확인한다.

## 9. 이관 시 보존할 계약

- 채팅은 인증된 Room 멤버에게만 허용한다.
- 플레이어와 관전자를 구분하지 않는다.
- text는 NFKC 정규화하지 않고 앞뒤 whitespace만 제거한다.
- trim 후 1~200자와 금지 Unicode category를 검증한다.
- 연결별 1초 rolling window당 2건 제한을 유지한다.
- nickname과 timestamp는 Client 입력이 아니라 Server 상태로 생성한다.
- 요청자를 포함한 Room 전체에 동일한 `chat_message`를 broadcast한다.
- 채팅을 저장하거나 history로 재전송하지 않는다.
- 성공 전용 응답을 추가하지 않고 broadcast echo를 성공 확인으로 유지한다.
