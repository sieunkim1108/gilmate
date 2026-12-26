# Web 구현 경계 및 체크리스트 (구현 전)
- React/TypeScript/Vite 제안. 파일·컴포넌트 상세 구조는 UX_SPEC 및 shared 계약 승인 후 확정.
- API 입력/응답 타입은 shared/contracts/openapi.json 기준 생성·검증. 직접 작성해 타입 원본이 분기되지 않게 한다.
- 검색/추천은 각각 최신 요청 세대로 상태를 관리하고 AbortController로 취소. 취소, 조건변경, 새 요청 후의 늦은 응답은 렌더하지 않는다. 서버가 제공하는 request_id는 진단용, 로컬 세대 id와 별도.
- 상태: 검색 전/검색 중/검색 빈 결과/검색 실패, 위치 권한 거절 및 수동 대안, 추천 로딩/취소/성공/일부 결과/빈 결과/입력 오류/429/502/503/504/네트워크 오류, 지도 렌더 실패. API 오류 정책은 임의 해석보다 shared 계약을 따른다. 429의 Retry-After 필수이며 누락 시 계약 위반으로 오류를 표시하고 재요청 루프를 수행하지 않는다.
- 후보는 route.id로 목록, 지도, 상세 선택을 연결. 지도 SDK 래퍼는 실제 geometry [lng,lat]를 변환해 렌더하되 입력 출발 좌표와 실제 경로 첫/끝점을 구별하고 임의 연결선을 그리지 않는다. 전체 ETA·거리·route_type·provider·evidence를 동일 ID로 표시하며, 목표 시간과 ETA 차이를 표시.
- 출처, 지도 attribution, evidence verified source+detail 표시. not_present는 충분한 데이터 범위에 근거한 source/detail로 미충족 표기하고, unknown은 미확인으로 표시. API는 각각 park/low_incline 한 건씩 총 두 레코드 필수; []·중복 kind·누락 kind면 표시에 쓰지 않고 계약 오류 처리. 실제 이용 가능/안전 보장 문구 금지.
- 개발 synthetic fixture는 명확한 '가상 데이터 / 실제 경로 아님' 배너 및 지도·데이터 구분. 운영 synthetic 장소 검색 및 추천 응답은 오류 처리, 장소 후보/카드/지도 표시 금지.
- 사용자가 선택한 주소·좌표는 요청 흐름 메모리에서만 유지하고 URL/query, localStorage/sessionStorage, 분석·콘솔·오류 추적에 쓰지 않는다.
- 터치 영역, 색 외 추가 정보, 키보드 포커스, 스크린리더 상태 안내, 작은 화면/데스크톱은 designer/UX_SPEC.md 기준 테스트.

상세 API 구현과 브라우저 테스트는 미실행. E-03과 TEST_PLAN.md를 참고하여 구현·검증을 진행한다.
