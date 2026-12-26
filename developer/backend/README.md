# API·라우팅 구현 경계 (구현 전)
- FastAPI/Pydantic 제안. HTTP controllers, application service, providers, candidate builder/validator/ranker 및 설명 formatter 분리.
- API 서버가 지오코딩 및 보행 공급자와 통신하며 URL·body 및 정확 위치가 접근 로그/오류 추적에 남지 않도록 설정. API 키 서버에만 존재.
- 외부 provider 응답은 명시된 type·단위·보행 mode 및 provenance로 정규화; 공급자 원문/응답에 대한 근거 없이는 geometry·편도 역순·평균 속도로 실제 경로를 대체하지 않는다.
- provider 원시 evidence []는 각 park/low_incline unknown 레코드로 정규화하여 API에는 서로 다른 두 종류를 각 1개씩 반환한다. not_present/verified는 source/detail 필수. 순환/실제 양방향 왕복, 요청 예산·deadline·중복 검사·ranking 규칙과 오류/부분 결과 상태는 ARCHITECTURE.md 기준.
- 계약 원본은 shared/contracts/openapi.json; 스키마·status/reason/partial/offset 필드는 실제 shared/contracts/openapi.json을 기준으로 통합한다.
- rate limit, provider timeout, invalid response 구분; 백엔드 내부 오류 세부정보는 sanitize. response request_id 및 429 Retry-After 필수 헤더 정책 적용. 오류 code/message에 원시 주소 및 좌표 등 민감정보 금지.
- 운영 시작 검사에서 synthetic fixture나 누락된 live provider 설정 차단, 실제 검색·추천 합성 응답 반환 금지. health는 앱 생존성 위주, 별도 배포 smoke check로 공급자 적합성·종속성 상태 검증.
- 실제 API 호출, 단위·통합 테스트는 미실행. TEST_PLAN.md의 gate E-01~04 이후 증거를 남긴다.
