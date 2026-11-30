# Account Protocol

## 1. 범위

이 문서는 현재 Server의 계정 생성, 로그인, 연결별 인증 상태와 인증 요구 계약을 정의한다.

포함 범위는 다음과 같다.

- 연결 시 제공되는 계정 capability
- `create_account` 요청과 `account_created` 응답
- `login` 요청과 `login_succeeded` 응답
- 계정 ID, 비밀번호, nickname 정규화 및 검증
- 연결별 인증 상태
- 계정 기능과 직접 관련된 오류 발생 조건

Room 생성·입장과 채팅의 전체 계약은 각 기능별 문서에서 정의한다. 이 문서에서는 해당 기능이 인증을 요구한다는 사실만 기록한다.

현재 계약을 확인한 실행 코드의 기준 파일은 다음과 같다.

- `server/app/protocol.py`
- `server/app/main.py`
- `server/app/account.py`
- `server/app/nickname.py`
- `server/app/account_repository.py`
- `server/app/database.py`
- `server/app/connection.py`
- `server/app/errors.py`

테스트 코드는 분석 기준에서 제외했다.

## 2. 계정 capability

WebSocket 연결 직후 Server가 보내는 `connected` message에는 다음 계정 capability가 포함된다.

```json
{
  "account_creation_supported": true,
  "login_supported": true
}
```

| 필드 | 타입 | 필수 | Nullable | 현재 값 | 의미 |
|---|---|---:|---:|---|---|
| `account_creation_supported` | boolean | 예 | 아니요 | `true` | `create_account` 지원 여부 |
| `login_supported` | boolean | 예 | 아니요 | `true` | `login` 지원 여부 |

위 JSON은 `connected` 전체 message 중 계정 기능이 소유하는 필드만 나타낸다. `connected`의 발생 조건과 전체 format은 Connection Protocol에서 정의한다.

## 3. 공통 계정 상태

인증 상태는 계정 자체가 아니라 WebSocket 연결별 `ClientSession`에 저장된다.

연결 직후 상태는 다음과 같다.

| 상태 | 초기값 |
|---|---|
| Account ID | `null` |
| Account nickname | `null` |
| Account request pending | `false` |

연결이 인증된 상태가 되려면 session의 Account ID와 Account nickname이 모두 존재해야 한다.

현재 인증이 필요한 기능은 다음과 같다.

- Room 생성
- Room 입장
- Room 내부 채팅

인증되지 않은 연결에서 인증 필수 기능을 요청하면 `AUTHENTICATION_REQUIRED`가 발생한다. 각 요청의 format과 처리 순서는 Room Protocol 및 Chat Protocol에서 정의한다.

로그아웃 message는 존재하지 않는다. 인증 상태는 WebSocket 연결이 종료되어 session이 제거될 때 함께 사라진다. 새 WebSocket 연결은 이전 연결의 인증 상태를 승계하지 않는다.

## 4. 입력 값 계약

### 4.1 Account ID

Account ID는 다음 규칙을 적용한다.

```text
입력 타입 확인
→ 앞뒤 공백 제거
→ 길이 확인
→ ASCII 영문자만 포함하는지 확인
→ 소문자로 변환
```

| 항목 | 계약 |
|---|---|
| 입력 타입 | string |
| 허용 길이 | 4~20자 |
| 허용 문자 | ASCII `A-Z`, `a-z`만 허용 |
| 앞뒤 공백 | 제거 후 검증 |
| 저장 및 Command 값 | 소문자로 정규화 |
| 대소문자 구분 | 저장소 primary key가 `COLLATE NOCASE`이므로 구분하지 않음 |

예:

```text
"  Alice  " → "alice"
```

숫자, underscore, hyphen, 한글 및 기타 문자는 허용하지 않는다.

### 4.2 Password

| 항목 | 계약 |
|---|---|
| 입력 타입 | string |
| 허용 길이 | 4~20자 |
| 공백 문자 | 포함 불가 |
| 앞뒤 공백 제거 | 수행하지 않음 |
| 대소문자 | 보존하고 구분함 |

공백 검사는 각 문자의 Unicode whitespace 속성을 사용한다. 일반 space뿐 아니라 tab, newline 등 whitespace 문자도 허용하지 않는다.

Password는 성공 응답에 포함되거나 Client에 다시 전송되지 않는다.

### 4.3 Nickname

Nickname은 다음 순서로 정규화한다.

```text
입력 타입 확인
→ Unicode NFKC 정규화
→ 앞뒤 공백 제거
→ 빈 문자열 확인
→ 길이 확인
→ 금지 Unicode category 확인
```

| 항목 | 계약 |
|---|---|
| 입력 타입 | string |
| 허용 길이 | 정규화 후 1~20자 |
| 앞뒤 공백 | 제거 |
| Unicode 정규화 | NFKC |
| 금지 category | `Cc`, `Cs`, `Zl`, `Zp` |

금지 category의 의미는 다음과 같다.

| Category | 의미 |
|---|---|
| `Cc` | 제어 문자 |
| `Cs` | surrogate |
| `Zl` | line separator |
| `Zp` | paragraph separator |

Nickname은 계정 생성 시 저장되며 로그인 성공 시 저장된 값이 반환된다.

## 5. `create_account`

### 5.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 모두 만족하는 연결만 요청할 수 있다.

- 아직 인증되지 않음
- Room에 들어가 있지 않음
- 동일 session에서 다른 계정 요청을 처리 중이지 않음

### 5.2 Format

```json
{
  "type": "create_account",
  "account_id": "alice",
  "password": "pass1234",
  "nickname": "Alice"
}
```

### 5.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"create_account"` 고정 |
| `account_id` | string | 예 | 아니요 | 생성할 계정 ID |
| `password` | string | 예 | 아니요 | 저장 전에 hash 처리되는 비밀번호 |
| `nickname` | string | 예 | 아니요 | 계정에 저장할 표시 이름 |

사용하지 않는 추가 필드는 현재 decoder에서 거부하지 않고 무시한다.

### 5.4 검증 순서

필드 존재 여부는 다음 순서로 확인한다.

```text
account_id
→ password
→ nickname
```

세 필드가 모두 존재하면 다음 순서로 값을 검증하고 정규화한다.

```text
account_id
→ password
→ nickname
```

Protocol 검증을 통과한 값은 계정 저장소에서도 다시 정규화·검증한다.

### 5.5 계정 생성 결과

Account ID는 대소문자를 구분하지 않고 중복을 확인한다. 대소문자만 다른 기존 ID가 있으면 중복으로 거부한다.

### 5.6 성공 응답 `account_created`

```text
Server → 요청 Client
```

```json
{
  "type": "account_created",
  "account_id": "alice",
  "nickname": "Alice"
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"account_created"` 고정 |
| `account_id` | string | 예 | 아니요 | 정규화되어 저장된 Account ID |
| `nickname` | string | 예 | 아니요 | 정규화되어 저장된 nickname |

응답은 요청 Client에게만 전송한다.

중요: `account_created`는 계정 생성 완료만 의미한다. 계정 생성 성공 후 session의 Account ID와 Account nickname은 설정되지 않으므로 Client는 자동으로 로그인되지 않는다. 인증 상태가 되려면 별도의 `login` 요청이 필요하다.

## 6. `login`

### 6.1 방향과 사용 조건

```text
Client → Server
```

다음 조건을 모두 만족하는 연결만 요청할 수 있다.

- 아직 인증되지 않음
- Room에 들어가 있지 않음
- 동일 session에서 다른 계정 요청을 처리 중이지 않음

### 6.2 Format

```json
{
  "type": "login",
  "account_id": "alice",
  "password": "pass1234"
}
```

### 6.3 필드 계약

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"login"` 고정 |
| `account_id` | string | 예 | 아니요 | 로그인할 계정 ID |
| `password` | string | 예 | 아니요 | 검증할 비밀번호 |

사용하지 않는 추가 필드는 현재 decoder에서 거부하지 않고 무시한다.

### 6.4 Credential 처리

`account_id`는 앞뒤 공백을 제거하고 소문자로 변환한 후 조회한다. Database 조회는 대소문자를 구분하지 않는다.

다음 입력은 모두 동일한 `INVALID_CREDENTIALS` 오류로 처리한다.

- Account ID가 비어 있음
- Account ID 길이 또는 문자 규칙 위반
- Password 길이 또는 whitespace 규칙 위반
- 존재하지 않는 Account ID
- Password 불일치
- 저장된 password hash format 또는 parameter가 올바르지 않음

단, `account_id` 또는 `password` 필드 자체가 누락됐거나 string이 아닌 경우에는 각 필드에 대응하는 별도 오류를 반환한다.

### 6.5 성공 시 session 변경

Credential 검증에 성공하면 응답을 보내기 전에 현재 session에 다음 값을 저장한다.

```text
session.account_id = 저장된 Account ID
session.account_nickname = 저장된 Nickname
```

이후 해당 WebSocket 연결은 인증된 상태가 된다.

### 6.6 성공 응답 `login_succeeded`

```text
Server → 요청 Client
```

```json
{
  "type": "login_succeeded",
  "account_id": "alice",
  "nickname": "Alice"
}
```

| 필드 | 타입 | 필수 | Nullable | 의미 |
|---|---|---:|---:|---|
| `type` | string | 예 | 아니요 | `"login_succeeded"` 고정 |
| `account_id` | string | 예 | 아니요 | Database에 저장된 Account ID |
| `nickname` | string | 예 | 아니요 | Database에 저장된 nickname |

응답은 요청 Client에게만 전송한다.

## 7. 계정 요청 진행 상태

`create_account`와 `login` 처리를 시작하기 직전에 session의 `account_request_pending`을 `true`로 설정한다.

다음 모든 경로에서 요청 처리가 끝나면 `false`로 복구한다.

- 성공
- 도메인 검증 실패
- Credential 실패
- Database 또는 예상하지 못한 내부 오류

처리 중 같은 session에서 다른 계정 요청이 들어오면 `ACCOUNT_REQUEST_PENDING`으로 거부한다.

계정 요청 진행 상태는 Server 내부 상태이며 wire field로 전송하지 않는다.

## 8. 오류 계약

계정 관련 오류는 요청 Client에게만 전송한다. 계정 오류를 다른 연결이나 Room에 broadcast하지 않는다.

공통 `error` format과 현재 message는 Error Protocol에서 정의한다. 이 절은 계정 기능에서 각 code가 발생하는 조건만 정의한다.

### 8.1 계정 상태 오류

| Code | 발생 조건 |
|---|---|
| `ALREADY_AUTHENTICATED` | 이미 인증된 session에서 계정 생성 또는 로그인을 요청함 |
| `ACCOUNT_OPERATION_NOT_AVAILABLE` | Room 안에서 계정 생성 또는 로그인을 요청함 |
| `ACCOUNT_REQUEST_PENDING` | 동일 session에서 다른 계정 요청을 처리 중임 |
| `AUTHENTICATION_REQUIRED` | 인증 없이 인증 필수 기능을 요청함 |

상태 조건 확인 순서는 다음과 같다.

```text
이미 인증됨
→ Room 내부 여부
→ 다른 계정 요청 진행 여부
```

둘 이상의 조건을 동시에 만족하면 먼저 확인된 오류를 반환한다.

### 8.2 Account ID 오류

| Code | 발생 조건 |
|---|---|
| `ACCOUNT_ID_MISSING` | 요청에 `account_id` 필드가 없음 |
| `ACCOUNT_ID_NOT_STRING` | `account_id`가 string이 아님 |
| `ACCOUNT_ID_EMPTY` | 계정 생성의 Account ID가 trim 후 비어 있음 |
| `ACCOUNT_ID_TOO_SHORT` | 계정 생성의 정규화된 ID가 4자 미만 |
| `ACCOUNT_ID_TOO_LONG` | 계정 생성의 정규화된 ID가 20자 초과 |
| `ACCOUNT_ID_INVALID_CHARACTER` | 계정 생성 ID에 ASCII 영문자 이외의 문자가 포함됨 |
| `ACCOUNT_ID_TAKEN` | 대소문자를 구분하지 않고 같은 ID가 이미 존재함 |

`login.account_id`가 string이지만 값 규칙을 위반하면 상세 Account ID 오류 대신 `INVALID_CREDENTIALS`를 반환한다.

### 8.3 Password 오류

| Code | 발생 조건 |
|---|---|
| `PASSWORD_MISSING` | 요청에 `password` 필드가 없음 |
| `PASSWORD_NOT_STRING` | password가 string이 아님 |
| `PASSWORD_TOO_SHORT` | 계정 생성 password가 4자 미만 |
| `PASSWORD_TOO_LONG` | 계정 생성 password가 20자 초과 |
| `PASSWORD_WHITESPACE_NOT_ALLOWED` | 계정 생성 password에 Unicode whitespace가 포함됨 |

`login.password`가 string이지만 값 규칙을 위반하면 상세 Password 오류 대신 `INVALID_CREDENTIALS`를 반환한다.

### 8.4 Nickname 오류

| Code | 발생 조건 |
|---|---|
| `NICKNAME_MISSING` | 계정 생성 요청에 `nickname` 필드가 없음 |
| `NICKNAME_NOT_STRING` | nickname이 string이 아님 |
| `NICKNAME_EMPTY` | NFKC 및 trim 후 nickname이 비어 있음 |
| `NICKNAME_TOO_LONG` | 정규화된 nickname이 20자 초과 |
| `NICKNAME_INVALID_CHARACTER` | 금지 Unicode category가 포함됨 |

### 8.5 Credential 및 내부 처리 오류

| Code | 발생 조건 |
|---|---|
| `INVALID_CREDENTIALS` | 로그인 입력 규칙 위반, 계정 없음 또는 password 불일치 |
| `ACCOUNT_CREATE_FAILED` | 계정 생성 중 예상하지 못한 예외 발생 |
| `LOGIN_FAILED` | 로그인 중 예상하지 못한 예외 발생 |

`INVALID_CREDENTIALS`는 Account ID의 존재 여부나 구체적인 password 실패 원인을 Client에 노출하지 않는다.

## 9. 메시지 및 상태 전이 순서

### 9.1 계정 생성 성공

```text
create_account 수신
→ 입력 검증 및 정규화
→ account_request_pending = true
→ 계정 저장
→ account_request_pending = false
→ account_created 전송
```

계정 생성 성공 후에도 session은 인증되지 않은 상태로 유지된다.

### 9.2 로그인 성공

```text
login 수신
→ 입력 검증 및 정규화
→ account_request_pending = true
→ Account 조회 및 password 검증
→ account_request_pending = false
→ session에 Account ID와 nickname 저장
→ login_succeeded 전송
```

### 9.3 실패

```text
요청 수신
→ Protocol 또는 계정 처리 실패
→ account_request_pending 복구
→ 요청 Client에게 error 전송
```

Protocol parsing 단계에서 실패한 경우에는 계정 처리 시작 전이므로 `account_request_pending`을 변경하지 않는다.

## 10. 이관 시 보존할 계약

신규 Account Protocol 구현은 다음 동작을 보존해야 한다.

- `create_account`와 `login`의 message type 및 필드 이름을 유지한다.
- Account ID는 trim 후 ASCII 영문자 4~20자인지 검증하고 소문자로 변환한다.
- Password는 trim하지 않으며 4~20자이고 Unicode whitespace를 포함하지 않아야 한다.
- Nickname은 NFKC 정규화와 trim 후 검증한다.
- 계정 생성과 로그인은 인증 전이고 Room 밖인 연결에서만 가능하다.
- 중복 Account ID는 대소문자를 구분하지 않는다.
- `account_created`는 자동 로그인을 의미하지 않는다.
- 인증 상태는 `login` 성공 후 응답 전 session에 설정한다.
- 로그인 값 검증 실패와 Credential 불일치는 `INVALID_CREDENTIALS`로 통합한다.
- 성공 및 오류 응답은 요청 Client에게만 전송한다.
- 로그아웃 및 인증 session 복구 protocol은 제공하지 않는다.
