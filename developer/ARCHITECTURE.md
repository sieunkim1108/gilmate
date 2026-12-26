# GilMate 개발·배포 설계 v0.2

상태: 역할 간 리뷰를 반영한 구현 전 설계 초안. 아직 서비스 코드, 지도/라우팅 외부 키, CI 실행, 실서버 배포가 없다. 수치·시한·테스트는 합의 및 파일럿을 위한 목표값이며 실제 측정 결과가 아니다.

## 1. 범위와 설계 원칙
- 서비스가 할 일은 도보 공급자로부터 검증 가능한 산책 경로를 받아 시간·선호·중복을 평가하고 최대 3개 추천하는 것이다. 산책 시작/이동 안내, 실시간 안전 보장, 개인 이력 저장, 생성형 AI는 MVP에 포함하지 않는다.
- 요청의 사용자 출발 좌표와 반환 geometry 좌표를 분리한다. 거리·시간은 왕복/순환 **전체** 보행 코스에 대한 공급자 추정치이며 단순 직선 거리 또는 임의 평균 속도로 대체 금지.
- 공원/경사 등 근거가 없으면 unknown으로 표시하고 추천 설명 자동 템플릿에서도 근거를 꾸며내지 않는다.
- 목표 시간은 선택 가능한 20/30/45/60분으로, 정확히 맞는 코스가 없으면 자동 시간 범위 확장 금지. 빈 결과에서 사용자에게 직접 다른 조건을 선택하도록 안내한다.
- 위치 사용 권한 거절로 전체 흐름을 차단하지 않는다. 모든 사용자가 제공자 기반 출발지 검색/선택 및 추천을 쓸 수 있어야 한다.
- 운영 장소 검색 및 추천 API는 실제 제공자 데이터를 사용한다. synthetic fixture는 테스트 및 독립 개발 UI에서만 허용하며 운영 환경에 반환하거나 실제 지도에 노출하지 않는다.

## 2. 제안 스택·경계

| 영역 | 제안 | 결정 이전 검증 |
|---|---|---|
| Web | React + TypeScript + Vite | 실제 모바일 사용, 키보드, 지도 렌더러 호환 |
| API | FastAPI + Python | Pydantic 요청 검증, OpenAPI 3.1 호환, 전체 오류 형식, async 요청 수명 |
| 지도 UI | 독립 MapRenderer 래퍼 | 타일/데이터 비용·정책·attribution·한국 표시·키 제한 |
| 검색 | GeocodingProvider | 한국어/서울 파일럿 주소 검색, 동명이인 장소 구분, 응답 필드/제한 |
| 보행 경로 | WalkingRoutingProvider | 공급자의 실제 한국 보행망, 거리/시간/geometry, 출발 snap, 순환/왕복, 쿼터/요금/약관 검증 |
| 데이터 저장 | 무계정·무위치 DB MVP | 로컬 저장/분석/서버/제공자 데이터 접근 범위와 삭제·보유 검토 |
| CI 및 런타임 | GitHub Actions, 정적 Web 호스팅+HTTPS API | 사용량 제한·비용·환경별 secrets·rollback 가능성 |

공급자 후보: OpenStreetMap 기반 서비스(예: GraphHopper), 별도 지도 호스팅 및 한국어 지오코더. 후보의 현재 제품 기능, 실제 지원 지역, 허용량, 라이선스·이용약관을 구현 전 공식 문서와 파일럿 요청으로 확인한다. 아직 특정 상용 공급자·요금제를 선택하지 않았으며 배포 실행도 하지 않았다.

## 3. 모듈 경계와 계약
- developer/frontend/: 입력·결과·상세 UI, 접근성, typed API client, 요청 세대 관리, 지도 wrapper.
- developer/backend/: HTTP controller/Pydantic schema, application service, 외부 공급자 어댑터, 후보 생성·검증·ranking, 설명 템플릿.
- developer/infra/: 환경별 빌드/배포·CI·관측성·rollback runbook.
- shared/contracts/openapi.json: 유일한 외부 API 스키마 원본. 변경은 역할 공동 검토 후 버전 관리, FE 타입/validation 생성 및 schema diff를 CI에서 확인한다.
- shared/fixtures/: synthetic 명시 mock 및 오류 케이스. 위치/주소 실개인정보·API 키 금지, 운영 노출 차단.

### 내부 인터페이스(개념)
1. GeocodingProvider.search(query, deadline) → 장소 후보 id, 제공자 표시 라벨, 위/경도.
2. WalkingRoutingProvider.route(start, waypoints, options, deadline) → 보행 profile, supplier id, 예상 시간·거리, 경로 선, 가능한 경우 경로 edge id/고도/POI 근거.
3. CandidateBuilder.generate(request, provider, deadline) → 반환된 실제 보행 경로 후보들과 실패 기록. 임의로 생성한 geometry 없음.
4. RouteValidator.validate(candidate, request) → 유효한 후보 또는 구체적 검증 실패 코드.
5. RecommendationService.rank(validCandidates, requestedPreference, requestedDuration) → deduplicate, score, loop 우선, 최대 3개.
6. DescriptionFormatter.describe(route.evidence) → 확인된 특성만 짧게 설명하고 미확인 정보를 구별.
7. MapRenderer.render(selectedRoute) → 같은 route.id의 GeoJSON geometry·출발/복귀 표시·공급자 attribution. API geometry가 검증된 뒤 렌더.

서비스 계층은 공급자 고유 응답에 의존하지 않으며 provider 경계에서 시간 초, 거리 m, 좌표 GeoJSON [lng, lat]로 정규화한다. API 처리 시 내부 Coordinate는 명명된 {lat,lng}로 전달하고 배열 순서는 지도/GeoJSON 변환 지점에서 명시한다. 공급자 자격 증명이나 원시 응답은 클라이언트/로그에 전달하지 않는다.

## 4. 요청과 응답 흐름
1. 장소 검색: 길이 1~100자 등 계약 검증 및 provider/label/coordinate 정규화, 최대 10개 결과 → 서버 검색 provider → 주소/시·구 등 신뢰 가능한 실제 표시 라벨 반환. 구별에 필요한 행정구역 제공 정보가 없으면 임의 추가 금지. 사용자 입력 주소/질문이 URL·일반 서버/프록시 접근 로그에 남지 않도록 POST JSON 방식 및 마스킹을 요청하였다(공용 계약 최신 원본 참조).
2. 브라우저의 동의가 있는 현재 위치 또는 사용자가 고른 출발 선택 좌표를 메모리에서 유지. 역지오코딩은 필수 아님: 현재 위치를 '현재 위치', 이름을 모르는 선택 좌표는 '선택한 출발 위치'로 표기.
3. POST /api/v1/recommendations: 출발지·요청 시간(분)·선호 검증. 서버가 개인정보 최소화한 request_id 발급. 서버는 start_offset_meters, end_offset_meters, return_gap_meters 및 공유 계약의 필요한 필드를 반환한다.
4. 일괄 후보 생성/검증 → 순환 후보 우선, 부족하면 실제 왕복 후보 → deduplicate, ranking. 응답은 최대 3개, 가능한 후보만 반환.
5. FE는 각 새로운 검색/추천마다 local generation id와 AbortController를 사용한다. 취소·조건 변경·화면 이동 또는 새 요청 이후 도착한 이전 응답은 업데이트 금지. API request_id는 서버 로그 연계 식별자로 사용하고 현재 generation과 혼동하지 않는다.
6. 경로 선택은 route.id 기준으로 지도/카드/상세에서 동기화한다. 지도 렌더 실패만 별도 상태로 취급하며 검증된 추천 카드와 거리·시간·출처는 유지한다.
7. 화면 이탈 시 요청 취소, raw 주소·좌표의 장기 보관 또는 분석 전송 금지. API 상태 오류 발생 시 선택 조건은 메모리에서 유지하고 해당 상태별 복구 동작을 제공. 공간적 이동 접근 동선은 실제 추천 전체 ETA·거리에서 제외되고 UI에서 별도 안내한다.

## 5. 후보 생성과 품질 게이트
### 5.1 제공자 호출 계획(임시 요청 예산)
- 보행 프로파일 walking/foot임을 공급자 계약·응답을 통해 확인. 자동차/자전거 profile로 대체 금지.
- 1차 순환 시도: 공급자가 순환 기능을 실제 지원하고 파일럿에서 정상 경로를 얻으면 그 기능 사용. 그 밖에는 명시적인 보행망 상 경유점 후보를 공급자 데이터에서 얻어 출발점-경유점-출발점 라우팅을 요청(경유점 계산 자체는 길의 존재를 의미하지 않음).
- 순환이 부족한 경우 왕복 후보: A→B 및 B→A 각각 보행 경로 API 요청, 편도 간 연결 가능성 확인 후 두 geometry를 같은 방향의 연속 복귀 경로로 이어 붙임. 단순 편도 geometry 역순 복제, 직선 연결, 왕복 거리/시간 임의 배수 계산 금지. 양 방향이 모두 유효할 때만 합산.
- 최대 6회 도보 provider 호출(실패 재시도 포함), 동시 호출은 최대 3개로 초기 예산을 제안. 남은 요청 수와 deadline을 넘기면 신규 시도를 종료. 제한의 숫자는 실제 provider 쿼터·지연·비용 측정 후 조정한다. 무한 재시도 금지.
- 1회 호출 타임아웃 제안 2초, geocoding 전체 3초, 추천 서버 전체 deadline 4.5초, 프런트 네트워크 제한 예시 7초. P95 목표 5초(외부 호출 포함)를 실측한 결과에 맞춰 승인 후 조정한다. 초기 운영에서 목표를 미달하면 숫자를 바꾸기 전에 예산/후보 생성 경로·제공자 적합성을 확인.
- 멱등적인 검색/라우팅·일시 네트워크 오류만 남은 deadline·쿼터 안에서 최대 재시도 1회(백오프 포함). 제공자 429는 Retry-After/쿼터 준수; 사용자 요청에서 반복 시도 금지.

### 5.2 후보 검증(하나라도 중대 오류면 추천하지 않음)
| ID | 검증 규칙 | 실패 |
|---|---|---|
| V01 | 실제 provider provenance, environment=live, mode=walking. dev synthetic은 별도 환경에서만 허용 | discard; 운영 fixture 차단 |
| V02 | 유한한 양수 distance_meters, duration_seconds 및 WGS84 좌표 [lng,lat] 값. LineString 2점 이상, 연속성 검사 및 공급자 세그먼트 연결 오류 차단 | discard |
| V03 | 요청 출발 좌표와 실제 경로 첫·끝점 각각 직선거리 ≤100m, 경로 첫·끝점 간 ≤20m(임시 파일럿 기준) | discard; 연결 없는 임의 경로 보완 금지 |
| V04 | 공급자 전체 산책 ETA가 요청 시간 ×[0.8,1.2] inclusive 범위. 예: 20분→960~1440초. 경계값까지 포함하고 비교에서는 반올림 금지 | discard; 자동 범위 확대 금지 |
| V05 | 순환은 복귀 출발이 일치하는 실제 closed loop; 왕복은 두 방향 각각 보행 공급자로 계산해 연결 가능한 경우만 합침. geometry의 거리/시간·출발/복귀 일치 검사 | discard |
| V06 | verified와 not_present 모두 신뢰 가능한 제공자 source와 detail이 필요; not_present는 충분한 데이터 범위에서 조건 미충족을 판정할 수 있을 때만 사용. 근거 없으면 unknown. provider 원시 []는 park와 low_incline 각각 unknown 1개로 정규화. API에는 park/low_incline 각각 1개(총 2개) 필수, []·중복 kind·누락 kind는 무효 응답으로 거절. | 원시 근거 downgrade(unknown) 및 두 kind 정규화; 잘못된 API 구조 거절 |
| V07 | provider 거리 및 ETA를 geometry/정규화 세그먼트와 교차 검사(허용차 측정 후 작성), 자료 불일치 또는 schema 파싱 오류는 무효화 | discard 및 공급자 오류 집계 |

V03 스냅 거리는 도보 연결 가능 여부와 다르다. 요청 위치와 실제 경로의 시작/끝이 떨어져 있으면 UI에 별도 표기하며, 두 점 사이를 임의 연결 선으로 그리거나 걸을 수 있음을 암시하지 않는다. 서버에서 start_offset_meters/ end_offset_meters는 요청 좌표 ↔ geometry 각 끝점의 직선거리, return_gap_meters는 geometry 양 끝점 간 직선거리로 산출한다. 거리 비교에는 표시용 반올림 금지. 이 수치는 실제 보행 연결 거리가 아니다. 반환 geometry의 첫·끝 좌표가 실제 경로 출발/복귀점이다.

V02/V05에서 더 강한 도보 연속성 검증을 위해 제공자 segment/edge metadata, waypoint snap 응답을 활용하고, 이상한 geometry jump·좌표 순서 역전·거리 불일치는 대표 경로를 보며 파일럿 허용 오차를 확정한다. 제공자 보행 경로를 이용했더라도 현장 통제·공사·보행 가능성/안전성을 보장하지 않는다.

### 5.3 중복 제거와 결정적 정렬
1. route.id는 각 검증된 전체 후보를 식별하며 요청 내 유일하게 부여. 후보 정렬 전후에도 유지.
2. 중복 판단: 공급자 안정적 edge-ID가 있으면 방향 무관 물리 구간을 정규화하여 길이 가중 두 방향 겹침 비율의 최솟값을 사용. 없다면 20m 간격 경로 점으로 재표본화, 각 방향에서 상대 경로 선 15m 이내 점 비율을 계산하고 두 비율의 최솟값 사용. 80% 초과를 중복으로 보는 초기 제안; reverse·근소 변형 및 인접 평행로 오판율 실제 데이터로 검증 필수.
3. 타깃 시간 적합점수 T = max(0, 1 − |ETA초 − 목표초| / (0.2 × 목표초)). 선호점수 P = 1 if 사용자의 park/low_incline에 대한 verified 근거, else 0. balanced는 P=0. not_present 역시 충분한 데이터 범위의 출처 및 detail이 필요하나 점수 보너스는 없다. 데이터 결측/부재를 verified로 가정하지 않음.
4. 잠정 종합점수 S = 0.8T + 0.2P. 순환 경로를 먼저 검토하고 부족한 자리(최대 3개)에 왕복을 추가. 유형별 점수 내림차순; 동점은 절대 시간 오차, 거리, 안정적 candidate id 순으로 정렬. 중복 group은 우선 유형 및 높은 점수 후보를 남김.
5. 실제 시간 초과 여부와 편차는 선택 조건과 함께 명확히 안내; 시간이 가까운 것과 경사/공원 선호 특성 일치 여부를 혼동하지 않음.

점수·중복 임계치는 기술 정책 초안이다. 적합성 테스트에서 편향/평행로 오매칭·시간 초과/선호 우선순위를 검증하고 팀 리뷰 후 수치를 확정.

## 6. 상태·오류·부분 결과 계약
시간 범위, 실제 보행 연속성, 양방향 중복, 왕복 합성 및 거리 산출은 런타임에서 검증해야 한다. OpenAPI JSON Schema의 필드·범위 검증만으로는 실제 경로의 타당성을 입증하지 못한다. 설계 합의는 공유 OpenAPI 계약의 최신 버전과 함께 검토한다. 아래 코드의 실제 철자 및 응답 필드 이름은 계약이 우선하며, 어긋날 경우 변경 PR 요청(개발자가 shared 임의 수정 금지).

| 응답/상태 | 조건 | FE 복구 |
|---|---|---|
| 200 ok, 1~3개 | 검증된 라이브 경로 | 카드와 지도, 출처 및 ETA 제약 |
| 200 ok + partial | 일부 처리 실패, 정상 경로 ≥1 | 정상 결과 유지 + 일부 결과라는 안내 |
| 200 no_results | 공급자 평가 성공, 적합 후보 0개 또는 명시적 미지원 지역 | 이유 코드별 조건/출발 위치 변경 |
| 400/422 | 입력 무효/schema 준수 실패 | 잘못된 조건 및 재입력 안내 |
| 429 | 요청 제한 | 계약상 Retry-After 헤더 필수; 해당 시간 준수, 반복 클릭 제한. 누락은 계약 위반으로 일반 429 자동 루프 금지 |
| 502 | 공급자 응답 무효/스키마 깨짐 | 오류 및 재시도. 정상 no_results로 둔갑 금지 |
| 503 | 공급자/서비스 일시 불가 | 조건 유지, 복구 후 재시도 |
| 504 | 공급자·전체 요청 deadline 초과 | 입력 보존, 재시도 또는 취소 |
| 네트워크 실패/취소 | HTTP 응답 없음 또는 자발 취소 | 네트워크 오류 vs 취소의 명확한 상태, 늦은 응답 무시 |
| 지도 타일/SDK 실패 | 유효한 경로 응답은 있으나 렌더 실패 | 목록/상세 값 유지, 지도 재시도 버튼 |

실패 중 정상 후보가 없고 평가 의도대로 완료하지 못했다면 no_results로 응답하지 않는다. 사유 별 오류와 request_id를 반환하되 공급자 URL·원시 응답·stack trace·정확한 주소·좌표를 오류 code/message에 포함 금지. 운영 로그에는 요청 ID·status·duration·provider 상태·유효 후보 수만 적고 raw request/response 제외.

## 7. 프라이버시·보안
- 지오코딩/라우팅 제공자에는 최소 위치·경로 생성에 필요한 데이터만 전달한다. 제3자 제공자 개인정보 처리 및 보유 정책은 공개 고지·계약 검토 후 승인. 현재는 사용자 위치를 서비스 DB에 저장하지 않는 MVP이며 공급자까지 미보유라고 단정 금지.
- 위치 권한은 사용자의 명시 동작 이후 요청. FE의 exact address/lat/lng를 localStorage·sessionStorage·브라우저 히스토리 URL·분석·에러 추적에 보내지 않는다. 서버 API 처리 수명 이내 메모리에만 유지.
- HTTP access log 및 프록시/에러 로깅에서 주소 query/body·전체 URL·좌표를 마스킹하고, tracing/troubleshooting에도 request_id 및 허용된 필드만 사용. PII 포함 가능한 공급자 에러 메시지 sanitized.
- HTTPS only, 환경 별 CORS origin 허용, 요청 길이·입력 필드·응답 크기 검증, 최대 요청량·동시성 제한, provider hostname allow-list 및 server-side 키 보호.
- local .env는 gitignore; .env.example에는 키 이름만. 비밀은 CI secret/런타임 secret injection. 프런트에 제공할 공개 지도키는 타일 공급자 정책상 가능 여부·origin 제한과 요청 한도를 확인 후 넣는다. 서버 routing key 노출 금지.
- 소스·라이선스·attribution 및 공급자 데이터의 캐시/재사용 범위를 계약에서 확인할 전까지 사용자 위치/요청/geometry persistent cache를 기본 비활성화한다.

## 8. 구현 게이트·테스트·릴리스
- E-01: shared 계약 승인 후 FE 타입·backend schema, success/partial/no_results/error fixtures 및 유효/무효 응답 검증.
- E-02: 파일럿 지역·실제 공급자 제한/키/비용·출처/정책 승인 후 실제 검색·보행 출발/복귀·거리/ETA·geometry·근거 및 지연 프로브.
- E-03: D-01/D-02 및 계약을 입력 UI, 지도/카드/상세, stale 응답·취소·오류 등 상태로 구현; synthetic 모드 명시.
- E-04: provider adapter, 요청 예산, V01~V07 검증, 순환·왕복·ranking·빈/부분 결과 및 개인정보 체크.
- E-05: 타입/lint/단위/계약/통합/UI 테스트 및 build, staging 검증, 관측성/오류·rollback runbook.
- X-01: PRD 수용 기준·UX 상태·API 계약 및 실제 환경 경로를 함께 대조하여 합의.

developer/TEST_PLAN.md에 구체 매트릭스와 실행 전제 및 테스트 목표, developer/infra/README.md에 staging/release 게이트·관측성 및 rollback 방식을 기록. 현재는 문서 리뷰만 완료한 상태이며 실제 테스트는 구현 및 credentials 제공 후 수행한다.
