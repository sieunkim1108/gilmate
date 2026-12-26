# GilMate 디자이너 구현 세션 기록

**일자:** 2026-12-26 / **기준:** UX·UI 명세 v0.2, UX Writing, OpenAPI v0.3.0(개발 연동); **상태:** 의존성 없는 인터랙티브 프로토타입 구현. 브라우저 및 실제 공급자 기반 검증은 통합 단계에서 별도로 수행해야 한다.

## 실제 역할 간 협의

| 제안/질문 | 상대 역할의 답변/합의 | 구현 결정 |
|---|---|---|
| Designer→Developer: 같은 origin API, response mode, schema, 실데이터 없는 환경의 검색 힌트와 포트 확인 | Developer: 8000 포트 API와 static root mount, demo/데모/가상 검색 시 두 모의 후보, 광장/정원 개별. 실제 주소 결과는 빈 배열. demo 좌표 (0,0)/(0.01,0.01), config synthetic 기본 및 live_ready는 키 설정 여부. Backend 54 pytest 통과로 보고, 실키·실데이터 미검증. | 데모 검색어 버튼/허용된 가상 검색어만 API POST. 응답 mode/request_id/필수 필드 검증, 데모 모드에서 실제 주소 입력 전송과 위치 요청을 차단. 자체 가상 후보나 라우팅 결과 만들지 않음. |
| Designer→Planner: 전체 목표 시간의 30분 기본선택과 순위 힌트 balanced, 지도 SDK 없는 경로 도식, demo/live 구분 제안 | Planner: 명시적인 30분 기본선택 및 상관없어요 동의. 지도 도식은 배경지도·실제 길안내·현장 검증 의미하지 않음, 데모 위치 권한 차단, live 요청 전에 데이터 전달 고지, unknown은 검증 특성처럼 표시 금지. | 30분/상관없어요 실제 라디오 기본 체크. 데모 강조 배너, 경로 도식 경고와 근거 상태, live 키 설정을 공급자 검증 완료처럼 표현하지 않음. |
| Root→Designer: 실제 route geometry의 투영, 원출발/S/E/offset 구별, 연결선 금지, no storage 및 async·오류 방어, 외부 의존성 없이 작성 | Root가 개발 계약 및 데모 검색 후보 재확인, 지도 미연동·실제 코스 검증 제외 조건 전달. | canvas에 geometry 좌표만 투영, 지형·도로·타일 없이 중립적인 격자 배경, 출발 위치 링과 S/E 표식, 좌표 겹침 시 실제 마커 위치를 유지하고 레이블 결합. 출발~S/E 및 S~E 직선거리 텍스트와 접근 연결로 미포함 안내. |

## 파일과 변경 요약

| 파일 | 이전 상태 | 구현 후 |
|---|---|---|
| prototype/index.html | UI 코드 없음 | 출발지 검색/데모 버튼, 시간·선호, 상태 및 결과 비교, 선택 도식/근거·출처 텍스트, 반응형 목록/상세 전환. 네이티브 라디오 및 상태 레이블, ARIA combobox/listbox, skip link. |
| prototype/styles.css | 토큰 문서만 존재 | 자연 녹색과 중립 배경, 명확한 입력·선택 경계, 모바일 한 열/탭·넓은 화면의 결과/도식 비교 영역. 44px 이상 주요 버튼, 키보드 포커스, reduced-motion, 360px 이하 대응. 외부 이미지·CDN 없음. |
| prototype/app.js | UX 상태와 API 계약만 정의 | 같은 origin config GET, places/recommendations POST, 명시 선호/선택 위치, 검색 debounce/abort/요청 세대 guard, 결과 route.id 동기화, 스키마·방어 검증, 0개/부분 성공/429/502/503/504/네트워크/지도 도식 실패 처리. 데모 모드 위치권한·실주소 검색 전송 차단. 로컬 저장소·외부 CDN/API 키 없음. |

## 구현·검증 사실과 한계

- 실제 실행: `node --check designer/prototype/app.js` 성공. OpenAPI v0.3.0 JSON의 config/route/recommendation 필수 필드와 UI 분기 대조. 색상 토큰은 기존 v0.2 문서의 대비 산식 계산을 활용했다.
- 개발자가 백엔드 54 pytest 통과, demo 두 anchor 및 4 durations 응답 검증을 별도 수행했다고 메시지로 보고했다. 이는 개발자 수행 결과이며 디자이너의 브라우저 검증 결과는 아니다.
- API 응답만 이용하고, 실패 또는 mode 불일치 시 오류 상태 처리. DEMO는 `synthetic` config와 같은 mode 응답에 한해 사용하며 장소, 예상 시간, 거리, 특징, geometry가 실제 산책 코스로 오인되지 않도록 UI에 반복 고지한다. live mode에는 geolocation 버튼 클릭 전 서버/공급자 전달 안내, 버튼 누를 때만 단회 요청. live key 존재는 실제 경로 데이터 출시 승인이나 공급자 동작 검증 결과가 아니다.
- 도식은 도보 좌표 WGS84를 화면에 국소 투영한 canvas 렌더일 뿐 정확한 베이스맵·지도 타일·지도 출발 접근 경로·현장 상태·실시간 길안내를 의미하지 않는다. 지도 SDK및 실제 attribution/이용 조건은 공급자 검증 후 별도 구현할 출시 게이트다.
- 오류는 UI 수치나 경로를 만들어내지 않는다. 부분 성공 때 실제 유효 후보만, 오류·실제 무후보·지도 도식 오류는 다른 상태로 분리한다. 429 유효 Retry-After를 재시도 UI에 반영하며 자동 재시도하지 않는다. mode/request/schema/geometry/times/offset/evidence 검증을 함으로써 API 응답 결측을 UI 임의값으로 채우지 않는다.
- 실제 320·360·390·768·1024·1440px 브라우저 레이아웃, 스크린리더/키보드, 모바일 터치, 지도 표시, rate limit, 취소의 race 조건, 사용자 5인 테스트, live permission/주소 전달 및 운영 데이터 로그/공급자 안전·약관 확인은 디자이너 세션에서 미실시. 통합 담당이 개발자 API와 함께 브라우저에서 기능·시각 검증한다. 모든 UX QA 항목을 '통과'로 올리지 않았다.
- Impeccable/Hallmark/Humanizer는 UX 문서 원칙을 수동으로 반영했다. 해당 외부 스킬을 설치하거나 전용 명령으로 화면 품질을 자동 검증하지 않았고 공개 사이트를 그대로 복제하지 않았다.

## 인계

`designer/prototype/`의 index.html/styles.css/app.js를 통합 담당 Root가 developer/frontend에 반영하고 같은 origin 서버에서 `데모 장소 검색 → 후보 클릭 → 산책 코스 찾기 → 후보 선택 → 경로 도식 및 상세 → 조건 변경` 실제 동작을 검증할 수 있다. 디자이너는 다른 역할의 폴더 및 GitHub를 수정하지 않았다.
