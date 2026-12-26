# Developer 교차 리뷰 기록

세션: GilMate MVP 품질 개선 / 2026-12-26. 개발자 역할만 변경. GitHub 직접 쓰기·배포·외부 공급자 호출을 하지 않았다. 실제 논의(메시지 순서/요지), 변경, 결정과 미결 사항을 기록하며, 진행 중 검증은 결정 여부와 구별한다.

## 1. 초기 진단·작업 범위
루트 AGENTS.md, developer/AGENTS.md, 기존 ARCHITECTURE.md, planner/PRD.md·BACKLOG.md, designer/UX_SPEC.md, shared/contracts/openapi.json·DECISIONS.md·fixtures 규칙을 읽었다.

| 검토 ID | 개선 전 부족했던 부분 | 위험 및 제안 |
|---|---|---|
| DEV-R01 | 후보 정렬·순환/왕복은 설명 수준 | 실제 길 연속성·출발 복귀·시간·증거를 못 검증하면 가짜/중복/부적합 추천 위험. 검증 게이트 V01~V07 및 시간·선호·dedup 정책을 제안. |
| DEV-R02 | 계약은 200/400/422/429/503 중심 | 외부 timeout/불가/응답 무효와 전부 계산했으나 후보 없음의 UX가 섞임. 502/504, no_results reason, partial/warnings, Retry-After 제안. |
| DEV-R03 | 주소 GET q 및 위치 미저장 원칙만 | 브라우저/프록시/서버 액세스 로그·분석에 원시 위치/주소 남을 수 있음. POST JSON, 마스킹 및 최소 처리·보유 정책 제안. |
| DEV-R04 | CI와 배포 일반 체크 | 공급자 실패 시 실제 검증·롤백 증거 부족. mock/live, gate, staging, 관측성, artifact SHA 및 rollback drill 계획 제안. |
| DEV-R05 | FE 지도·목록 동기화 및 로딩만 개괄 | 조건 변경 시 느린 응답 overwrite, 지도상의 요청 좌표와 실제 시작점 혼동. request generation 취소, offset 표시, 지도 오류 복구, 개인정보 보안 계획 제안. |

소유권: developer/ 하위의 문서만 수정. shared 계약은 Root에게 변경 요청. 로컬 초안에는 Git 저장소 메타데이터가 없어 git status 명령이 실패했으므로 브랜치나 커밋 생성·비교를 수행하지 않았다.

## 2. 실제 교차 대화(시간 순, 발화 요지)
| 순서 | 발신 → 수신 | 대화/질문 및 실제 답변 |
|---|---|---|
| D-01 | Developer → Root | 검증/timeout·부분 결과/검색 주소 로깅/CI·rollback/좌표 증거 개선을 제안. 502/504, 503/429, rule reason, partial/warnings, POST 장소 검색·q 로그 제외 요청. |
| D-02 | Planner → Developer | 시간 ±20% inclusive/자동확장 금지, 출발 snap ≤100m, 같은 점 복귀, 양방향 중복 >80%, 왕복 검증, verified/unknown, stale·현실 검증 게이트 질의. |
| D-03 | Developer → Planner | 초 단위 inclusive, 양끝점↔요청 출발 각각 ≤100m와 양끝점 gap≤20m(잠정) 제안. 검증되지 않은 접근 동선 연결 금지, 안정 edge-ID 또는 20m 샘플·15m 근접의 양방향 최솟값 >80% dedup, A→B/B→A 독립 보행 요청. 일부 실패 시 정상 후보 남으면 partial, 정상 후보 없고 평가 미완료면 502/503/504. raw 주소/좌표 로그·provider 개인정보 고지 필요. |
| D-04 | Root → Developer | POST places/search, 502/504/503/429와 Retry-After, reason/partial/warnings 변경안 접수 · shared 수정은 Root가 수행. 잠정 snap/복귀 판정 및 PRD/UX 테스트 추적성 요구. |
| D-05 | Developer → Designer | 요청 세대 기반 stale 차단, no_results vs 공급자 오류와 partial/429 카피·복구, 요청 좌표 vs 실제 경로 시작/끝 표기, 가짜 데이터 운영 차단, 지도 오류 시 목록/attribution 보존 검토 제안. |
| D-06 | Designer → Developer | request_id vs 로컬 세대·취소, 장소 label/역지오코딩, route.id 기반 선택·왕복 총시간/거리 및 geometry provenance, Evidence 상태·synthetic 차단 질문. |
| D-07 | Developer → Designer | 로컬 request-generation과 서버 request_id 용도 분리. POST 및 상태별 계약 변경 요청 수락 상황 설명. Place.label은 실제 제공자 행정구역/도로 및 이름 사용, 결측 임의 작성 금지. GPS '현재 위치', 역지오코딩 필수 아님. 경로 총 ETA·거리, verified source/detail, unknown vs not_present, 운영 synthetic 차단, 지도 렌더 실패 시 정상 카드 유지 답변. |
| D-08 | Developer → Root | 양끝점 좌표는 geometry로 도출, 별도 요청 start echo는 불필요. start/end_offset_meters(요청↔geometry 끝점 간 직선거리), 실제 연결선 표시 금지/보행 보장 아님 제안. 시간·dup·왕복·오류·label 합의 내용 공유. |
| D-09 | Planner → Developer | 시간 목표이며 최대 제한 아님, 초과 차이 명시, 요청 & 실제 geometry 위치 구분/연결선 미표시, 100m/20m/80% 및 resampling은 시제품 검증 후 보정, API 상태 및 위치 최소화 반영에 동의. |
| D-10 | Designer → Developer | start/end_offset_meters 및 요청 위치·실제 S/E를 점과 범례로 표시, 연결선 없음. 상세 '직선거리 약 n m, 실제 연결 경로 미확인' 및 '경로까지 이동은 예상 시간·거리에 포함되지 않아요' 문구. source/detail 및 attribution 하단 고정(컨트롤이 가리지 않음). 429 기다림/자동 재요청 금지; partial 수동 재요청·오류별 메시지 반영 동의. |
| D-11 | Root → Developer | shared 초안 필드 start_offset_meters/end_offset_meters/return_gap_meters(≤20m), POST 장소 검색, 429 Retry-After, 502/503/504, partial/warnings/reason 및 template-only 고정 방향 전달. 런타임 경로 검증은 schema 검증과 별개이며 developer 단위/E2E 계획 요청. |
| D-12 | Developer ↔ Planner | Developer가 AC ID 매핑 요청, Planner가 AC-01 장소검색, AC-02 위치권한, AC-03 입력, AC-04 실제 도보·시간·복귀·중복/왕복, AC-05 근거, AC-06 결과 상세/지도 및 접근 동선, AC-07 응답 상태, AC-08 요청 세대, AC-09 데이터모드, AC-10 개인정보, AC-11 출시 게이트 제공. TEST_PLAN에 반영. |
| D-13 | Root → Developer | Planner 재검토: not_present도 충분한 정보 범위의 source/detail 필수, bonus는 verified만. PlaceSearchResponse에서도 synthetic 운영 API/UI 배제, 오류 code/message 원본 주소·좌표 노출 금지. 요청 사항을 개발자 설계·FE/BE 경계·테스트 계획에 반영했다. |
| D-14 | Root → Developer | 공유 계약에 각 park/low_incline evidence 1개씩 총 2개 및 429 Retry-After 필수 명시. provider 원시 []는 두 unknown로 정규화하고 API []·중복 kind·누락 kind는 무효 응답 거절. 설계·테스트·FE/BE 경계에 반영. |

## 3. 조정 결과(제안 상태/구현 전)
| ID | 리뷰 전 → 후 변경 | 이유·협업 결과 |
|---|---|---|
| DEV-D01 | 후보 적합도 일반 → 실제 공급자 provenance, geometry continuity, walking, 거리·ETA 검증 V01~V07 | Planner 정책에 바탕; 계약만으로 실제 도보를 보장하지 않음. |
| DEV-D02 | '출발점 근처' → snap ≤100m 각 끝점 및 return gap ≤20m(임시 정책) + 지도 마커/직선거리/연결 미확인, 실제 경로 밖 접근 이동 제외 | 세 역할 논의, 성급한 추측 및 접근 거리 오인 최소화. 파일럿 검증 뒤 숫자 보정. |
| DEV-D03 | 모호한 점수 → inclusive ±20%, 선호 verified만 보너스, 순환 우선, deterministic ranking·중복 제거, 왕복은 양방향 각각 요청 | Planner 정책 구현 가능하도록 구체화. 점수 가중치/중복 샘플은 개발자 초안이며 실제 테스트 이후 승인 필요. |
| DEV-D04 | 503 등 단순 실패 → no_results, partial, 429 Retry-After, 502/503/504, network/cancel, 지도 오류 분리 | Root에 요청·검토, Designer 복구 카피와 연결. 실제 API field 값은 shared 최신 계약이 원본. |
| DEV-D05 | 위치 미저장 선언 → POST query·URI/응답 body 로그 마스킹·요청 메모리 수명·운영 monitoring allow-list·지도/provider 정책 검토 | 정확 위치의 비인가 잔류·노출 방지. 제3자 정책은 외부 문서 확인 후 결정. |
| DEV-D06 | 환경/배포 개요 → CI/계약/fixture 분리, 요청 예산, staging 검증·관측성 및 rollback plan | P95 목표와 실제 데이터 사용 가능성이 먼저 검증되어야 운영 진행. |
| DEV-D07 | 테스트 일반 분류 → AC-01~11 ↔ Q-01~06, 단위 U-01~12, 계약 C-01~09, 외부 mock I-01~12, UI E2E UI-01~13와 실제 공급자/릴리스 검증 절차 | Planner ID에 추적 가능; 수치, 환경·실행 명령·SHA·실패 결과 기록하도록 개선. |

## 4. 변경 파일
- ARCHITECTURE.md: 설계 및 API/실제 보행 검증·정렬·개인정보 명세 구체화.
- backend/README.md: 공급자 어댑터/스키마/실패 및 운영 데이터 모드의 구현 경계.
- frontend/README.md: latest request, UX/지도 동기화, 개인정보/운영 synthetic 차단.
- infra/README.md: 테스트·staging·배포 게이트, metrics, 오류 및 rollback 문서.
- TEST_PLAN.md: 수용 기준 traceability, 테스트 사례와 실데이터 검증/실행 전제.
- REVIEW_LOG.md: 실제 메시지 요지, 변경 전후, 미결·검증 상태.

## 5. 검증 진행·미결
### 이번 세션에서 실행
- PowerShell로 개발자/공유 계약/기획자/디자이너 문서·공통 AGENTS 규칙을 읽고 수정 범위를 검사.
- git status는 해당 로컬 초안에 .git이 없어 실패. GitHub 직접 쓰기·커밋·push가 수행되었다고 보고하지 않는다.
- 정적 점검 명령: PowerShell에서 ConvertFrom-Json으로 shared/contracts/openapi.json을 읽고 POST 장소 검색, 각 429/502/503/504, RateLimited 필수 Retry-After(최소 1초), route offset/gap 경계 100/100/20, evidence 2개 및 not_present source/detail 조건, PlaceSearchResponse data_mode, template source를 assertion했다. 문서 ID는 정규식으로 검사. 결과 PASS: AC-01~11 추적성 포함, 단위 사례 12·계약 9·통합 12·UI E2E 13, 검증 게이트 7 및 실제 교환 요지 14행. 확인 대상은 문서 스키마/카운트이며 테스트 사례의 실행 성공이 아니다.
- 스키마 리뷰와 문서 설계만 수행. 실제 구현, 지도 SDK, 보행 제공자, API key 설정, 사용성 측정, CI, 실서버 배포 및 rollback은 미실행.

### 공동 확인 및 실행 전 의사결정
- 파일럿 지역/공개 샘플 장소·공급자/지도·지오코딩 선택, 한국 도보 지원/쿼터·타임아웃·가격·정책·라이선스·캐시·attribution·개인정보 처리, 인증 키/비용 승인.
- 실제 provider edge/단위·geometry 연속성과 거리 비교 허용치, 100m/20m/샘플/중복 80% 오판율·순위 가중치 및 호출 예산/5초 목표 검증·보정.
- 공용 계약 변경안은 Root가 작성·검토; 개발자는 해당 영역을 직접 수정하지 않음. 오류 status·reason과 offset 필드 이름/경계에 대한 fixture 정적 검증 후 실제 런타임 테스트 필요.
- 서버 환경·CI workflow·패키지 manifest·테스트 runner·지도 SDK 및 실제 staging 구현과 팀 배포 승인.

문서 단계의 결정은 팀의 설계 합의 초안이지 운영 성능, 데이터 정확도, 공급자 지원, 라이선스 적합성 또는 출시 완료의 증거가 아니다.
