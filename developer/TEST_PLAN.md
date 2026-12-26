# 테스트 계획·품질 게이트 v0.2

상태: 설계 및 테스트 사례 명세. 단위 코드, UI, provider key, 배포 환경은 아직 없으므로 아래 모든 구현 기반 검증은 미실행이다. 공유 스키마 검사(별도 shared 도구)는 구체적 결과를 공동 검토함. 가상 경로 데이터는 synthetic 테스트임을 명시하고 실제 경로 또는 사용자의 위치처럼 보이지 않게 한다.

## 1. 추적성·출구 기준
| ID | PRD/UX 요구와 연결 | 개발 작업 | 차단되는 실패 |
|---|---|---|---|
| Q-01 | AC-01, AC-02: 수동 출발지·위치 권한 대안 | E-01/E-03 | 위치 권한 거부로 추천 불가, 주소 검색 stale |
| Q-02 | AC-03, AC-04: 20~60분 선택·최대 3개 유효 추천·타입 | E-02/E-04 | 비도보/시간범위/출발·종료 불일치, 가짜 경로·기타 후보 표시 |
| Q-03 | AC-05, AC-06: 선호 확인/미확인과 거리·시간 투명 표시 | E-03/E-04 | verified 근거 무결성, ETA/거리·선호·route.id 혼용 |
| Q-04 | AC-07, AC-08: 빈/부분/실패/취소/로딩과 지도 실패 | E-01/E-03/E-04 | 시간초과를 no_results로 오인, 늦은 결과 덮어쓰기, 무한 재시도 |
| Q-05 | AC-09, AC-10: live/synthetic 분리·위치 미저장 | E-04/E-05 | fixture 운영 유출, 원시 위치 로그·클라이언트 영구 저장, 키 노출 |
| Q-06 | AC-11 및 UX 접근성 목표: 성능·접근성·모바일·배포 운영 | E-03/E-05/X-01 | PRD/UX 수용 기준·배포 승인 미충족, rollback 검증 누락 |

구현 후 각 테스트 ID, 실행 명령, commit SHA, 환경, fixture id 또는 개인정보 제거한 샘플 식별자, 실제 결과·미해결 이슈, 수행자·일시를 PR에 남긴다. 본 문서는 계획만 기록하며 pass/fail을 선기입하지 않는다.

## 2. Unit: 순위·정규화·검증
테스트 예상값은 synthetic fixture 사용(서비스로 내보내지 않음). 거리 상수는 임시 파일럿 정책이며 실제 적용 후 보정될 수 있음.

| ID | Given/When | 기대 결과 | 기준 |
|---|---|---|---|
| U-01 | duration 정책=20분, ETA 959/960/1200/1440/1441초 | 범위 밖 959,1441 제외, 경계 960/1440 포함. 임의 확장 없음 | Q-02,V04 |
| U-02 | 30/45/60 각 목표, ETA 목표×0.8 및 ×1.2 | 양 끝 포함, 입력 enum 밖·NaN·음수·0 무효 | Q-02,V04 |
| U-03 | mode=car 또는 source 누락, 운영 synthetic | 추천에서 제외/운영 구성 실패 | Q-02,Q-05,V01 |
| U-04 | GeoJSON [lng,lat]의 유효 값 vs 역순·유한하지 않은 값·점 1개·비연속 geometry | 무효 후보 제외, 좌표 배열 swap 오류 탐지 | Q-02,V02,V07 |
| U-05 | start/end offset=100m 및 gap=20m 경계, 경계 초과 입력 | 경계 포함, 하나라도 초과하면 제외. 값을 반올림한 뒤 판정하지 않음 | Q-02,V03 |
| U-06 | 닫힌 루프/실제 두 방향 왕복, 왕복 복귀 segment 미존재·비연결 | 유효한 루프/왕복만 total time/distance 계산, 단순 reversed path 및 연결 임의 생성 금지 | Q-02,V05 |
| U-07 | park 또는 low_incline에 verified 근거 있음 / 근거 출처 누락 / unknown / not_present / provider 원시 [] | verified+source+detail만 점수 보너스, not_present도 충분한 범위의 source/detail 필수 및 0 보너스, 근거 없으면 unknown downgrade, 각각의 kind 1개씩 총 2개 레코드로 정규화, 상태 설명 차별 | Q-03,V06 |
| U-08 | 거의 같거나 정반대 순서의 geometry/공유 edge, 분리된 경로 | 중복 기준 >80%면 동일 group에서 높은 우선순위 후보 하나, 별개 후보 유지 | Q-02 |
| U-09 | 80% 중복 정확 경계와 81%, 인접 평행로 | >80%만 중복. 평행로의 오판율은 파일럿 표본으로 확인 후 허용차 보정 | Q-02 |
| U-10 | 시간 적합·선호 조합, 여러 루프/왕복 및 동점 후보 | 순환 먼저, 그룹 내 S 내림차순/동점 규칙, 왕복으로 부족한 자리 채움, ≤3개, 동일 요청 내 ID 유지 | Q-02,Q-03 |
| U-11 | 경로 후보의 누락된 특성으로 템플릿 생성 | 허위 특성/안전성/확정 시간 생성 금지, MVP description_source=template | Q-03 |
| U-12 | 동일 입력에 순서가 다른 동일 후보 응답 | 순위·dedup 결정이 재현 가능하고 후보 ID/결과 selection 오류 없음 | Q-02,Q-03 |

## 3. Contract / privacy
공유 OpenAPI와 synthetic fixture 정적 검사는 shared 도구로 수행. 구현 시 아래 runtime 대응까지 추가한다.

| ID | 검증 | 기대 |
|---|---|---|
| C-01 | 장소 검색 POST JSON, q 없는/너무 긴 값, valid places(시/구/도로 제공 정보 포함), 빈 배열 | 요청 검증 및 200 empty, data_mode 및 request_id 포함, 최대 10개 Place 및 provider/label/coordinate. 운영 synthetic 검색 응답 금지. 주소를 URL에 포함하지 않음 |
| C-02 | 요청 duration/preference/start 좌표 범위 무효 | 400/422 JSON 오류 shape(code,message,request_id); raw 좌표 및 provider URL 미노출 |
| C-03 | 200 ok 정상 1~3개 + synthetic/live 구분 + offset/gap | ID 유일, geometry 순서, 필드와 단위, 응답이 최신 shared 계약 일치 |
| C-04 | 200 no_results reason 규정, routes=[] 및 메시지 | 정상 계산에서 적합 후보 없음/지역 미지원 사유 구분 |
| C-05 | 200 partial 정상 후보 1개 이상, warnings | 상태·카피 구분, 실패한 가짜 경로 없음 |
| C-06 | 429 Retry-After, 502/503/504 에러 | 동일 오류 구조로 분리, 429 Retry-After 필수(미존재는 계약 위반), 지연 값 준수, 요청 ID 추적 |
| C-07 | verified/not_present Evidence detail/source 누락, evidence []/누락/동일 kind 중복, non-template description, no_results와 비어있지 않은 list | 계약 단계 무효 응답 차단 |
| C-08 | FE 생성 API 타입/백엔드 schema 차이 및 shared 계약 버전 변경 | schema diff/타입 재생성 결과 CI 확인, 호환성 검토 없는 변경 block |
| C-09 | 로그 샘플 + 에러 추적의 합성 위치·주소 문자열·api key 탐지 | 서버 프록시/앱/FE 분석·오류 로그와 브라우저 저장소/URL, FE 번들에서 정확 주소/좌표·routing key 0건 |

실제 경로 유효성은 JSON 필드 스키마만으로 보장되지 않으므로 U-series/I-series 및 운영 표본 검증이 추가로 필요하다.

## 4. Integration: 외부 공급자 mock
| ID | 입력/실패 | 기대 결과 |
|---|---|---|
| I-01 | 정상 place provider + 정상 순환 provider | 정규화된 실제 모드 mock 응답·source 및 후보 validation·ranking. fixture는 synthetic으로 격리 |
| I-02 | 순환 부족 + A→B/B→A 정상 provider mock | 실제 두 호출 및 total ETA/거리·중복 조합 검증, 부족 시 가능한 후보만 반환 |
| I-03 | 양 방향 중 하나 실패/비연결 | 왕복 후보 폐기, 실패를 빈 결과로 오분류하지 않음 |
| I-04 | 제공자가 5xx/timeout/invalid shape, 정상 경로 없음 | 각각 503/504/502 (실패 사유 판정 정책); 가짜 경로/no_results 금지 |
| I-05 | 일부 실패 + 정상 후보 1개 | 200 ok partial, 정상 후보만 표시 및 이유 |
| I-06 | 검색/추천 provider 성공하나 유효 후보 없음 | 200 no_results에 적합 후보 없음 또는 확인된 미지원 지역 사유 |
| I-07 | provider 429 및 Retry-After | 한도 준수, 서비스 정책대로 429 및 Retry-After, 자동 무한 요청 금지 |
| I-08 | 공급자 지연·재시도 실패·다중 카운트 | 동시 호출≤3, 총 호출≤6 및 4.5초 server deadline 초안 준수; 재시도 최대 1회·시간 예산 차감 |
| I-09 | 환경 mode=production + synthetic/key 누락 | 운영 부팅/배포 차단 또는 운영 API/UI 노출 거부 (정상 사용자 결과로 표시 금지) |
| I-10 | contract-invalid provider payload & 오류 문자열 안에 query, lat/lng, token | data error로 분류; 서버 로그/클라이언트 응답 sanitized |
| I-11 | provider 발급 geometry의 시작점/끝점 offset 경계 및 거리·ETA 불일치 | V02~V07 기준에 따라 유효한 후보만 반환, 실제 경로 검증 전 정책 오차 확정 필요 |
| I-12 | no_results/partial/error에 제어 가능한 request_id 및 status 로그 | 추적 가능·raw 위치 미포함·동일 요청 통계 일치 |

## 5. E2E: 웹 사용자 흐름 (모바일·데스크톱)
| ID | 시나리오 | 기대 |
|---|---|---|
| UI-01 | 위치 권한 명시 요청 후 수락 → 시간·선호 설정; 거절/실패/권한 미지원 | 거절 시 수동 검색으로 완료 가능; permission 요청 강제 없음 |
| UI-02 | 유사한 두 장소 후보, 현재 위치·수동 선택 | 제공자 실제 구별 라벨, 좌표+선택 id 일치, 이름 임의 생성 없음 |
| UI-03 | 검색어 연속 수정·검색 취소·프런트 지연 응답 | 최신 search generation만 반영, 취소·조건 변경 이전 응답 무시 |
| UI-04 | 30분 추천 후 20분으로 빠르게 변경·이전 추천 늦게 도착 | 최신 generation만 카드/지도/상세 업데이트, 잘못된 시간 혼용 0건 |
| UI-05 | 정상 1~3개 카드 클릭, 지도와 상세 전환 | route.id 일치, 제공자/whole route 시간·거리·유형·선호 근거 일치 |
| UI-06 | 요청 위치와 실제 경로 시작/복귀 마커 위치 차이 | 사용자 위치/실제 S/E 구별 및 텍스트 범례, 직선거리/연결 미확인·이동분 미포함 카피. 두 점 연결선 미표시 |
| UI-07 | loading, cancel, timeout(504), 502, 503, 429, offline, no_results 각각 | 조건 보존, 상태별 카피 및 적합 복구 CTA, 429 대기 제약, 자동 재요청 금지 |
| UI-08 | 정상 추천 일부 결과 + 일부 실패, verified/unknown/not_present 섞임 또는 계약 위반 evidence [] | 카드 유지, 일부 결과 안내 및 상태 차별, verified/not_present source/detail 및 제공자 attribution. API []·중복 kind·누락 kind는 무효 응답 오류 처리 |
| UI-09 | 지도 SDK/타일 실패, 목록은 성공 | 텍스트 후보 그대로 유지, 지도 미표시/재시도 안내, 출력이 실제 지도를 그렸다고 암시 금지 |
| UI-10 | dev synthetic / 운영 synthetic 차단 | dev 가상 데이터 명시 배너, 운영에서 실제 장소 검색 및 추천 후보처럼 표시 금지 |
| UI-11 | 320px급 모바일·태블릿·데스크톱, 키보드 탐색/포커스/스크린리더 | designer/UX_SPEC의 대비·크기·포커스·지도 텍스트 보완·컨트롤 가림 점검 |
| UI-12 | 사용자 검색→추천→선택 전체 과업 | PRD 목표 시간 내 수행과 오류 회복 여부; 시간 목표는 초기 가설임을 표시 |
| UI-13 | 위치/주소 포함 합성 입력으로 요청·화면 전환 및 종료 | localStorage/sessionStorage/history/분석·오류 추적에 raw 위치 없음, 네트워크 정보는 승인 공급자에 최소 전달 |

## 6. 공급자 실경로 파일럿 E-02 (실행 전 승인)
준비: 실제 제공자 API 키 및 사용량 제한, 공식 제공 정책(한국 보행 모드, geometry 및 출처 표시, 캐시, 저장·라이선스, rate limit, response structure·quota, 지도 SDK) 확인. 비용 발행 가능성이 있는 실제 호출은 승인된 파일럿 횟수 내 수행한다.

- 파일럿 지역과 시간/상태는 planner 승인. 개인 거주지·실사용 위치 대신 공개 공원/역 등 공개 시작점 가상 요청 예시로 검사.
- 표본 제안: 승인된 공개 출발점 5개 × 20/30/45/60분 × balanced(20개 요청), park/low_incline 각 대표 5개 별도(10개) + 미지원 영역/데이터 결측·왕복 fallback 검증. 공급자 쿼터 및 비용 내 조정하고 산출한 요청 실제 수 기록.
- 각 실제 반환 코스의 provider walking profile/source, GeoJSON 방향·경로 연속성, 순환/양방향 왕복, offset/gap, 거리/시간, 목표 시간 ±20%, 설명과 확인된 증거를 수치로 기록. 지형·현장 접근 제한·보행 안전은 확인된 제공자 데이터의 범위만 명시.
- fixture, 실제 경로 및 raw 사용자 위치 혼용 금지; 저장/공개가 허용되지 않는 공급자 응답의 원문을 repo에 첨부하지 않고 검증 요약과 식별자만 기록.
- 성능 측정 목표: staging에서 개인정보 제외한 공개 테스트 출발점·조건 기준 최소 50회 이상(실제 provider 예산 승인 필요) 정상/실패 유형 분리해 P50/P95 latency와 sample size, 오류율, partial/no_results 분포를 기록. 추천 API P95≤5초는 목표(실측 결과 아님). 타임아웃 및 요청 예산도 이전 단계에서 검증.
- 통과 기준: 실제 추천으로 표시된 후보에서 V01~V07 중대 오류 0건, 민감 정보 로그·키 노출 0건, 불확실한 특성/가상 경로 실제 추천 노출 0건, 5명 중 4명 이상 독립 완주·60초 내 흐름 목표 등 PRD 사용성 검증 결과. 불일치 예시와 승인/보류 근거 기록.

## 7. 명령 및 실행 증거 (현재는 계획)
- FE 설치 완료 후: npm ci, npm run lint, npm run typecheck, npm test, npm run build, npm run test:e2e 등 패키지 스크립트 정의 및 lockfile 검토.
- API 설치 완료 후: python -m pytest 및 lint/type-check 도구 명령 정의, provider mock test.
- 공유 계약: shared 검증 스크립트 실제 파일명 및 명령을 공동 테스트 결과에서 참조.
- 운영: staging의 /health, 승인된 공개 조건 추천 smoke, synthetic 실패 시나리오와 로그 감사, rollback drill. production은 승인 없이는 미실행.

현재 package manifest, Python 프로젝트 의존성, E2E runner, secrets, CI workflow, 실제 환경은 없으므로 위 명령은 향후 명령 예시이며 실행하지 않았다.
