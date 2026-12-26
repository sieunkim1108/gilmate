# 기획자 교차 리뷰 기록 — 2026-12-26

범위: 이번 기획자 하위 세션에서 실제 운영한 교차 검토와 planner/PRD.md·BACKLOG.md의 개선 근거. 기록은 에이전트가 교환한 메시지의 핵심 요약이며, 사용자 인터뷰 기록이 아니다. 실행한 실서비스 테스트와 계획상 테스트는 명확하게 구분한다.

## 1. 시작 상태와 검토 기준

- 기존 로컬 초안의 planner/PRD.md(v0.1), BACKLOG.md, planner/AGENTS.md, root AGENTS.md, shared/DECISIONS.md 및 shared/contracts/openapi.json을 읽어 비교했다.
- 소유권: 기획 폴더만 편집했다. 공유 계약/디자인/개발의 변경은 해당 역할과 조율했다. 이 하위 세션에서 GitHub에 직접 쓰기/배포하지 않는다.
- 기획 품질 기준: 1) 사용자 목표와 실제 추천의 관계, 2) MVP 우선순위 및 수용 조건 추적, 3) 실패/결측/취소의 정직한 처리, 4) 안전 및 개인정보 주장 제한, 5) 실제 경로 증거 없이는 출시 승인하지 않는 운영 기준.
- 기존 PRD에는 문제 가설, JTBD, P0/P1/P2, 시간 ±20%, 최대 3코스, 가상 fixture 차단, 위치 미저장 목표가 있었다. 긍정적인 방향은 그대로 유지했다.

## 2. 1차 기획 문제 발견 및 변경 요청

| 리뷰 ID | 발견 | 영향 | 초안 제안 |
|---|---|---|---|
| PLN-R1 | 20/30/45/60분과 ±20%가 목표인지 최대 시간인지 불명확 | 20분을 선택했는데 24분을 보여주면 사용자의 실제 기대와 충돌 가능 | 목표 시간으로 명시, 범위 양 끝 포함, 목표 초과 표시, 자동 확장 금지 |
| PLN-R2 | "근처 출발/순환 우선, 왕복 가능"에 실제 복귀/중복 판정이 없음 | 실제 경로 연결·복귀가 불명확하거나 같은 코스를 반복 추천할 수 있음 | 실제 도보 geometry 검증, 역방향 포함 중복, 순환과 왕복 검증 기준, 스냅점 고지 |
| PLN-R3 | 공원/완만 선호와 확인/결측의 의미가 모호 | 사용자가 근거 없는 코스도 원하는 조건 충족이라고 오인 | 강제 필터가 아닌 순위 힌트, verified만 가점 |
| PLN-R4 | 정상·무후보·실패/부분 성공·지도 단독 실패·취소가 충분히 구별되지 않음 | 오류가 무후보처럼 보이거나 늦은 응답으로 오래된 지도 출력 | 상태별 처리와 최신 요청 보호를 AC에 포함 |
| PLN-R5 | 검증 증거/출시 게이트가 엄밀하지 않음 | 합성 테스트를 실제 경로 검증으로 오인, 잘못된 공개 배포 | P0-AC 연결, 단계별 게이트, 공급자/위치 데이터 이용 범위 및 검증 목표 구분 |

## 3. 실제 역할 간 대화 및 결정

### 3.1 Planner ↔ Designer — 시간, 선호, 유저 흐름

**Planner 질문:** 선호를 강한 필터가 아닌 순위 힌트로 두면 확인/미충족/자료 부족을 구분해 보여줄 수 있는가? 0~3후보, 로딩·취소·실패·fixture, 순환/왕복과 실제 근거 고지는 어떤 UI·카피가 필요한가?

**Designer 회신 요약:**
- 입력에서 사용자의 조건은 단일 선호(참고할 길)로 표시하고 결과 evidence의 상태 확인됨/미충족/자료 부족을 별개로 표현. unknown을 확인된 선호로 묶지 않음.
- 권한 거절은 수동 검색으로, 검색 0개는 별도 상태로, 로딩은 취소 가능하게 설계. 요청 세대를 비교하여 이전 결과를 노출하지 않음. 공급자 오류의 경우 조건을 유지해 재시도, 지도만 실패하면 텍스트 유지·지도 재시도.
- 카드에 전체 예상 시간/전체 거리, 순환/왕복, 선호 상태를 표기하고 상세에는 출처와 현장 정보가 미검증될 수 있음을 고지. "안전한/최고/확실한" 등 검증되지 않은 표현 피함.
- 반문: 시간 선택은 최대 시간이 아니라 목표 시간인가? 선호 복수가 필요한가? 결과 화면과 상세 화면 안전 안내 수준을 분리할 수 있는가?

**Planner 응답 및 결정:** 목표 시간, ±20% 정책(실제 제공자 검증 전 가설) 유지. 목표 초과 후보는 예상 시간 및 초과 차이를 알려 최대 예산으로 오해하지 않도록 함. 단일 선택만 P0, 복수 선호 P1 후보. 결과에는 추정 시간 안내를 짧게, 상세에는 제공자 출처와 실제 안전/통행 보장이 아님을 명시. (PLN-R1, R3, R4; AC-03/05/06/07/08/09)

### 3.2 Planner ↔ Developer — 후보 유효성, 데이터, 실패

**Planner 질문:** 시간 ±20% inclusive/자동 확장 없음, 출발 스냅 범위와 실제 복귀, 경로 중복·왕복, 선호 근거 및 no_results/오류와 실데이터 검증 게이트의 기술적 타당성은?

**Developer 회신 요약:**
- 도보 제공자 이동 ETA를 초 단위로 비교, ±20% inclusive 동의. 신호/휴식 등의 추정 한계 고지.
- 초기 스냅 목표: 원 입력에서 geometry 양 끝 각각 ≤100m 및 양 끝 간 ≤20m. 스냅은 연결 보장 아님.
- 방향이 반대인 동일 edge도 같은 segment로 정규화해 양방향 길이 겹침 >80%를 중복 후보로 검토. stable edge ID가 없으면 재표본화(예: 20m) 및 근접 매칭(예: 15m)의 양방향 최소 비율 방식 제안. 실제 실험 전 숫자 고정은 금지.
- 순환을 먼저 선정하되 부족 시 실제 제공자가 A→B 및 B→A 방향을 각각 도보로 계산한 왕복만 추가. 단순 reverse 금지.
- provider 평가가 완료되고 부적합 후보만 있으면 정상 빈 결과, 일부 실패가 있어도 유효 후보가 있으면 partial, 유효 후보 0개이며 평가 미완료는 오류(502/503/504 등). 사용자 재시도 제공.
- verified만 가점; unknown/not_present는 0이지만 표시를 구별. 정확한 좌표/검색어가 URL·HTTP query/body 로그와 분석/오류 추적에 남지 않도록 고려. 제공자에게 전달되는 항목을 설명. P95 5초는 측정 조건과 분리.

**Planner 응답:** 시간/선호/순환/왕복 정책에 동의. 스냅과 중복 수치를 실데이터 시제품 이후 보정하도록 표시. 접근 동선 미검증 안내와 개인정보 최소화를 AC-04/06/10/11에 반영하고 서버 오류와 사용자 흐름을 분리함. (PLN-R2, R3, R4, R5)

### 3.3 Planner ↔ Root ↔ Designer/Developer — 계약과 화면 재조정

**Root 결정 요청/합의:** 장소 검색은 POST JSON body(검색어 URL 노출 금지), 정상 no_results reason(no_eligible_routes/unsupported_area), 일부 공급자 실패 + 최소 1개 유효 후보일 때 200 partial, 유효 후보 0개 + 평가 실패는 502/503/504/429 등 오류. Route에 start_offset_meters/end_offset_meters(각 ≤100m 초기 정책)·return_gap_meters(≤20m 초기 정책)를 추가하며 요청 좌표 에코나 임의 접근 연결선은 금지. 접근 동선은 코스 시간/거리의 계산 범위가 아니라는 점 강화.

**Planner → Designer 교차 확인:** 일부 정상 후보만 확인했을 때 부분 성공 안내, 사유별 무후보 행동, 원출발점·실제 경로 시작/복귀지점 구별과 임의 연결선 금지, 접근 이동은 코스 ETA/거리에 포함되지 않는 문구를 요청.

**Designer 회신 요약:** 위 상태·카피 반영 동의. 원출발점·실제 경로 시작점·복귀지점을 지도 범례/상세 위치 정보에서 구별하되 직선거리만 표시. 실제 연결 경로는 확인되지 않았으며 접근 이동은 ETA/거리에 포함되지 않음을 안내. partial:true 결과는 유효 코스와 짧은 일부 성공 안내를 표시하고 재요청 가능.

**Planner 반영:** PRD v0.2에 Root 계약과 상호 답변 내용을 추가, AC-06의 위치 표기·접근 동선 미포함을 명시. 실제 shared/ 및 API 수정 책임은 Root에 있음. 계약 필드와 동작 자체의 구현/테스트 완료 여부는 미실행. (PLN-R2, R4, R5)

## 4. 변경 전과 후 비교

| 항목 | 변경 전(v0.1) | 변경 후(v0.2) | 확인할 증거 |
|---|---|---|---|
| 시간 정책 | ±20% 초안, 목표/최대 혼동 가능 | 목표 시간·초 단위 경계·초과 고지·자동 완화 금지 | 경계/초과 E2E 테스트, 사용성 실험 |
| 경로 구별 | 순환 먼저, 불가능하면 왕복 | 양방향 도보 제공자 응답, 복귀/스냅/중복 후보 검증, 접근 미포함 | 실제 geometry, edge/거리/경로 예제 |
| 선호 | 확인되면 점수, unknown | 단일 선택·순위 힌트·verified만 보너스, 3상태/출처 | 근거 데이터, 가중치/상태 표시 확인 |
| 결과·오류 | 핵심 정상/빈/실패만 대략 정의 | 정상/무후보 사유/partial/평가 실패·지도 단독 실패 및 상태별 행동 | 계약 및 fixture, 실제 실패/부분 성공 테스트 |
| 최신 요청 | 명시 없음 | 요청 취소/재검색 시 오래된 응답 차단 | A→B 경쟁조건 테스트 |
| 개인정보 | 정확한 사용자 위치 저장 0건 목표 | URL/로그·분석/브라우저·서버·외부 전달 항목 최소화 검증 포함 | 설정과 실제 로그·스토리지 감사 |
| 요구 추적 | 기능/수용 기준이 별도 목록 | AC-01~11과 P0/백로그 의존성·검증 증거 연결 | 추적 테이블 일치, 공동 리뷰 |
| 출시 기준 | 지표 목표 중심 | 실데이터·후보 임계값·UX/API/CI·비밀/개인정보 G1~4, 합성 성공을 실증으로 사용 금지 | 공급자 실험, 통합 및 승인 기록 |

## 5. 검증 결과 및 미결 사항

### 문서·정적 검토
- 기존 문서 및 API를 읽고 P0 요구사항 정책/미흡한 상태를 비교했다.
- 기획-디자인-개발-Root 간 실제 메시지를 교환하고 요구사항·공통 계약 관련 결정에 반영했다.
- PRD의 AC-01~11 및 백로그의 역할별 작업/의존성/출시 게이트 추적을 문서 수준에서 작성했다.
- 파일 수준 AC 번호 검증은 아래 실행 결과에 별도 기록한다.

### 실제 검증이 남은 영역
- 파일럿 지역/라우팅·지도·지오코딩 공급자 최종 선정, 실제 도보 모드/순환·왕복·경로 복귀/스냅/중복 기준 실험, 공원·경사 근거 정의.
- 외부 서비스 제공자의 현지 데이터 정확성, 이용 조건/출처 표시·위치 전달 및 로그 정책 확인.
- 사용자 대상 모바일 usability(5명 중 4명 목표, 과업 시간 60초 목표), API P95 목표 ≤5초 측정(환경 등 함께 기록), 실제 서비스 로그와 위치 데이터 잔존 여부 감사.
- 이 세션에서 실제 프론트엔드/백엔드 코드를 실행, 실제 공급자/보행 실증, 사용자 조사, GitHub 직접 쓰기 또는 공개 배포하지 않았다. 모든 수치는 목표/검증 전 가설이며 G2~G4는 미통과 상태이다.

### 문서 검증 — 실행 결과

검증: PowerShell로 PRD의 AC-01부터 AC-11까지 정확한 수용 기준 표 행을 매칭하고, BACKLOG에서 각 ID가 문자열로 명시적으로 참조되는지 비교했다.

- 초기 검사: PRD 11/11, 백로그 일부 ID가 AC-01~03 등 축약 범위로만 표현되어 정확한 문자열 검증 실패.
- 수정: 역할별 백로그의 AC 참조를 정확한 ID로 풀어 표기했다.
- 재검사: PASS: PRD exact AC rows=11, BACKLOG references=11.
- 검증 범위: 요구사항 추적 문서의 구조/참조 일치에 한정. 실제 경로 품질·라우팅 로직·서비스 응답시간·운영 보안 및 배포는 검증하지 않았다.

### 공유 계약 v0.2 최종 교차 검토

shared/contracts/openapi.json v0.2.0을 다시 직접 읽고 AC-01~11과 비교했다. POST 장소 검색(body), 입력 enum, 실제 도보 geometry 및 전체 시간/거리 설명, 스냅/복귀 직선거리 3종과 좌표 에코 금지, template-only, 정상 1~3개/partial/정상 no_results 사유, 오류 429(Retry-After)/502/503/504 및 synthetic 표시가 대체로 일치함을 문서 수준에서 확인했다. 직접 문구 충돌 1건을 Root에 전달했다: AC-05의 "verified만 출처·근거와 선호 보너스를 갖는다"와 계약의 Evidence verified 및 not_present 모두 source/detail 필수 조건. not_present도 충분한 데이터 범위를 출처·근거로 입증해야 하고 verified만 선호 가점을 받는 것이므로 해당 AC 문장 교정을 요청했다. 또한 PlaceSearchResponse의 synthetic도 운영 화면에서 차단하고, 요청 시간과 응답 ETA 상호 비교, 연속 geometry/왕복 양방향 공급자 응답, 중복 및 evidence kind 유일성, 최신 요청·지도 상태, 로그/오류 메시지의 원본 주소 및 위치 제외는 스키마만으로 완전히 검증할 수 없으므로 런타임/UI/운영 게이트에 남긴다고 전달했다. 실제 API 호출이나 배포 테스트는 수행하지 않았으며, 공유 계약·PRD 등은 임의 수정하지 않았다.

**수정 및 재검토:** Root가 위 AC-05 충돌 및 AC-09 범위 개선을 승인하여 PRD의 선호 및 실제 데이터 모드 정책, AC-05와 AC-09 문장을 조정했다. verified와 not_present에 충분한 데이터 범위·source/detail이 필요하며 verified만 가점, unknown은 판단 자료 부족으로 표기하고, synthetic 장소와 경로 모두 운영 검색 후보/지도/카드를 차단한다. PowerShell에서 OpenAPI Evidence의 조건부 required/source/detail, PlaceSearchResponse 및 RecommendationResponse의 synthetic enum, PRD 수정 문장을 비교하여 PASS(모두 일치)를 확인했다. 이는 문서 및 스키마 구조 확인으로 운영 동작 증명은 아니다.

## planner/pilot-v1 — P-03 파일럿 범위 검토

기준 커밋 96f602b의 HANDOFF, ADR-008/009/017~021, OpenAPI 0.3.0, PRD §3~8, BACKLOG, PILOT_PLAN을 대조했다. [실행 판정표](PILOT_CHECKLIST.md)를 추가했다. 기존 계획의 지역·공급자 미결 상태와 P0를 유지한다.

- 결정 근거. 기본 경로 부족과 선호 근거 부족을 구별하려고 공개 장소 세 곳 × 네 시간부터 고정했다. 같은 장소·시간에서 선호만 바꾸는 두 건은 비교용이다. 대표성이나 수요를 추정할 표본은 아니다.
- 수동 검토. PRD의 P0 여덟 행을 AC별로 D/E 작업 및 P-03, X-01과 대조했다. E-01은 계약 선행 작업이다. developer/backend/app.py의 LIVE_SEEDS 세 쌍과 요청별 반복을 확인했다. 공통 계약 변경은 필요 없다.
- 정적 검사. 저장소 루트 PowerShell에서 아래 명령으로 PASS를 확인했다. AC 11개 순서·P0 참조, 기본 12칸, 시간 경계 16개, 선호 3종을 검사했다. 문장 의미와 실제 동작은 자동 검사 범위 밖이다.

```powershell
@'
import re,json,pathlib
read=lambda p:pathlib.Path(p).read_text(encoding='utf-8-sig')
p,b,c=[read('planner/'+n+'.md') for n in ('PRD','BACKLOG','PILOT_CHECKLIST')]
a=json.loads(read('shared/contracts/openapi.json'))['components']['schemas']['RecommendationRequest']['properties']
ids=lambda s:re.findall(r'^\| (AC-\d+) \| Given .*When .*Then ',s,re.M)
rows=re.findall(r'^\| (AC-\d+) \| ([^|]+) \| [^|]+ \| [^|]+ \| [^|]+ \|$',c,re.M)
assert ids(p)==[r[0] for r in rows]==['AC-%02d'%i for i in range(1,12)]
assert set(re.findall(r'AC-\d+',p.split('## 3.')[1].split('## 4.')[0]))==set(ids(p))
for ac,refs in rows:
 for ref in refs.split(', '):assert '| '+ref+' | P0 |' in b
t=re.findall(r'^\| (\d+) \| (\d+) \| (\d+) \| (\d+) / (\d+) \| 미실행 \| 미실행 \| 미실행 \|$',c,re.M)
assert [[int(i) for i in r] for r in t]==[[m,m*48,m*72,m*48-1,m*72+1] for m in a['duration_minutes']['enum']]
assert all(x in c for x in a['preference']['enum'])
print('PASS 11 AC, P0 links, 12 cells, 16 boundaries, 3 preferences')
'@ | python -X utf8 -
```

다음 인계는 기획의 생활권·공개 장소 합의와 개발의 공급자 조건·호출 상한 확인이다. 개발은 왕복 양방향 증거, 디자인은 목표 초과·접근 제외·지도 실패의 모바일 과업 증거를 남겨야 한다. 이번 검토에서는 API·브라우저·현장·CI·사용성 검사를 실행하지 않았다. G2~G4 보류.

## 2026-12-27 — P-03 서울 후보지 및 공급자 공식 문서 검토

[비교표·출처·실행 조건](PILOT_REGION_PROVIDER.md)에 1차 제안을 기록했다. 서울시 공원·교통 안내와 시민기자 답사기를 구분했다. 역·공원·가교를 반복 비교하기 좋은 서울숲을 추천한다. 여의도는 수변 왕복, 상암은 계단과 경사 검증에 남긴다. 실제 경로 품질에 따른 순위는 아니다.

- 공식 자료 교차 검토. GraphHopper 가격표와 약관 §3·5·6·14, 크레딧 및 한도 FAQ, 개인정보 정책과 출처 표시 지침을 대조했다. 무료 상업 개발 허용 문구가 달라 적용 확인을 보류했다. 독일 서버 최대 5주 보관 조건 때문에 개인 위치 실험을 분리했다.
- 재현 명령. 저장소 루트에서 다음 명령으로 호출 패턴을 확인하고 크레딧을 0.1 단위 정수로 재계산했다.

~~~powershell
git grep -n -E 'LIVE_SEEDS|create_task|geocode|round_trip|profile' -- developer/backend/app.py developer/backend/providers.py
python -c "b=14*3*20; assert [b+9,b+42,b+42+20,b+42+20+60]==[849,882,902,962]; print('PASS')"
~~~

- 확인 결과. seed 3개 동시 실행과 기본 검색 요청을 확인했다. Python 정적 검사에서 출발점 A/B/C, 월 요금 4개, 검색 횟수·왕복·재시도에 따른 예산 84.9 / 88.2 / 90.2 / 96.2가 일치했다. 고유 외부 URL 13개를 집계했다. 가격표는 조회일 기준이며 실제 차감량과 계약 청구액은 미확인이다.
- 후속 검증. 생활권과 장소를 합의하고 현장 접근을 확인한다. 개발에는 Basic 초당 1건 제어와 지연 측정, 디자인에는 외부 보관 안내와 출처 노출 확인을 요청 사항으로 남긴다. 실제 공급자 호출·가입·결제·현장 조사·사용자 과업은 수행하지 않았다. P-03과 G2는 진행 중이다.

## 2026-12-27 — 서울숲 1차 지역 확정 및 P-03 실행 인계

사용자가 서울숲을 확정했다. [시나리오와 인수 기준](SEOUL_FOREST_PILOT.md)을 기준으로 계획·판정표·지역 비교·백로그의 현재 상태를 맞췄다. 과거 검토 기록은 당시 판단으로 보존한다. 공유 결정 문서의 ADR-006에는 지역 확정과 공급자 미결을 분리해 반영할 것을 제안한다.

- A30을 최초 점검과 표본에 한 번만 포함해 비용과 중복 집계를 줄인다. A30P/L은 선호 비교에만 쓴다. B는 건물 관통, C는 입체 교차 오류를 본다. C 미검색과 무후보, 가교 미경유와 단절을 다르게 판정해 실패 원인을 구분한다.
- 최초 검사에서 AC 번호 축약 표기가 개별 ID로 검출되지 않았다. 모든 작업·AC 참조를 전체 ID로 풀고 아래 검사를 다시 실행했다. 14개 고유 조합, ETA 경계 28개, OpenAPI 필드와 상태·종류, 개발 5개와 디자인 4개 요구사항의 AC 11개 연결을 확인했다. 필드 존재와 문서 정합성 검사이며 실행 증거는 아니다.

~~~powershell
@'
import json,re
from pathlib import Path
s=Path('planner/SEOUL_FOREST_PILOT.md').read_text('utf8')
a=json.loads(Path('shared/contracts/openapi.json').read_text('utf-8-sig'))['components']['schemas']
p=a['RecommendationRequest']['properties']
rows=re.findall(r'^\| (\w+) \| ([ABC]) \| (\d+) \| (\w+) \| (\d+)–(\d+) \| 미실행 \|$',s,re.M)
expected={(x,m,'balanced') for x in 'ABC' for m in p['duration_minutes']['enum']}|{('A',30,v) for v in p['preference']['enum']}
assert len(rows)==len(set(r[0] for r in rows))==14 and rows[0][0]=='A30'
assert {(x,int(m),v) for _,x,m,v,l,h in rows}==expected
for i,x,m,v,l,h in rows:
 assert (int(l),int(h))==(int(m)*48,int(m)*72)
 assert i==x+m+{'balanced':'','park':'P','low_incline':'L'}[v]
for schema,fields in [('Route','mode geometry start_offset_meters end_offset_meters return_gap_meters'),('ConfigResponse','data_mode live_ready'),('RecommendationResponse','partial status reason')]:
 assert set(fields.split())<=a[schema]['properties'].keys()
for k,f in [('Route','route_type'),('RecommendationResponse','status'),('RecommendationResponse','reason')]:
 assert all(v in s for v in a[k]['properties'][f]['enum'])
part=s.split('## 3.')[1].split('## 5.')[0]
assert set(re.findall('AC-[0-9]+',part))=={'AC-%02d'%n for n in range(1,12)}
assert len(re.findall(r'^\| DEV-',s,re.M))==5 and len(re.findall(r'^\| UX-',s,re.M))==4
print('PASS 14 scenarios, 28 ETA limits, contract, 9 requirements, 11 AC')
'@ | python -X utf8 -
~~~

현장·브라우저·실제 공급자 호출은 미실행이다. 다음 단계는 기획의 현장 기준점·예산 확인, 개발의 요청 제한과 저장 점검, 디자인의 전송 전 고지 검토다. 역할별 전달 사항은 문서에만 남겼다. 지역 확정으로 공급자 계약과 공개 배포를 승인하지 않는다.

## 서울숲 공급률 및 G2 판정 기준 v1

[판정 기준](G2_DECISION.md)과 [결과 템플릿](G2_RESULT_TEMPLATE.md)을 추가하고 시나리오와 체크리스트의 미정 문구를 갱신했다. 기존 P0와 공유 계약은 그대로 유지했다.

- 결정. 12건에서 한 건이 약 8.3%p를 차지한다. 10건 이상으로 두 건까지 허용하되 같은 장소 또는 같은 목표 시간에서 두 번 실패하면 통과시키지 않는다. 서로 다른 조건에서 한 번씩 발생한 실패와 국소적 공급 공백을 구분한다. 실측 전 기획 가설이다.
- 부분공급은 선택 가능한 후보가 있으므로 공급에 포함한다. 부적격 노출과 개인정보 위반은 공급 수로 상쇄할 수 없다. 보류와 실패가 함께 있으면 실패를 우선한다.
- 아래 PowerShell 명령으로 시나리오와 템플릿 ID 순서, 일곱 증거 항목, 공급 여부 4,096조합과 판정 2,187조합을 대조했다. 공급 기준 통과 조합은 49개(무실패 1 + 한 건 실패 12 + 장소·시간이 모두 다른 두 건 실패 36)였다. G2 조합은 0 통과 1개, 1 보류 127개, 2 실패 2,059개다. 이는 규칙의 조합 수이며 실제 통과 확률이 아니다.

~~~powershell
@'
from pathlib import Path
from itertools import product
import re
read=lambda n:Path('planner/'+n+'.md').read_text('utf8')
t=read('G2_RESULT_TEMPLATE')
ids=lambda s:re.findall(r'^\| ([ABC]\d\d[PL]?) \|',s,re.M)
assert ids(t)==ids(read('SEOUL_FOREST_PILOT')) and len(set(ids(t)))==14
base=[i for i in ids(t) if i[-1].isdigit()]
assert set(base)=={x+y for x in 'ABC' for y in ('20','30','45','60')}
for s in (t,read('G2_DECISION')):
 assert re.findall(r'^\| (G2-\d+) \|',s,re.M)==['G2-0'+str(i) for i in range(1,8)]
def supply(missing):
 return 12-len(missing)>=10 and all(sum(i[0]==x for i in base if i not in missing)>=3 for x in 'ABC') and all(sum(i[1:]==y for i in base if i not in missing)>=2 for y in ('20','30','45','60'))
n=0
for bits in product((0,1),repeat=12):
 m=[i for i,b in zip(base,bits) if b]
 assert supply(m)==(len(m)<=2 and len(set(i[0] for i in m))==len(set(i[1:] for i in m))==len(m))
 n+=supply(m)
assert n==49
counts=[0,0,0]
for states in product((0,1,2),repeat=7):
 result=2 if 2 in states else 1 if 1 in states else 0
 assert result==max(states)
 counts[result]+=1
assert counts==[1,127,2059]
print('PASS 14 IDs, 7 gates, 4096 supply patterns, 2187 gate patterns')
'@ | python -X utf8 -
~~~

수동 검토에서 기본 11건 확정과 C 미확인은 공급률 보류, 전체 공급과 왕복 미구현은 G2 보류, 여기에 부적격 노출이 확인되면 실패로 구분했다. 템플릿은 미실행 상태다. 기획은 회차별 집계와 최종 판정, 개발은 공급자·차감·오류 증거, 디자인은 위치·근거·출처 표시 증거를 준비한다. 실제 API·현장·브라우저 검증은 미실행이다.

## 서울숲 A30 최초 실행 전 검토 · 기준 c682e92

[실행표](A30_RUNBOOK.md)를 시나리오와 회차 기록지에 연결했다. 실행 권한·과금·위치 노출 위험이 검색부터 발생하므로 추천 전에 첫 검색을 별도로 통제한다. P01~P08은 외부 검색 전 조건, S1~S6은 최초 요청에서 확대까지의 증거다.

- git grep -n -E 'setTimeout|places/search|recommendations' developer/frontend/app.js 및 git grep -n -E 'LIVE_SEEDS|create_task|live_ready|partial|warnings' developer/backend/app.py 결과를 확인했다. 320ms 입력 대기와 세 seed 동시 작업 생성 때문에 UI 조작 횟수로 공급자 호출 수·간격을 추정하지 않는다.
- 수동 판정 대조. 검색 불일치는 추천 미실행·중단, 유효 후보가 있는 부분 응답은 부분공급·중단, 차감 지연은 보류, 부적격 노출과 차감 지연이 겹치면 중단이다. 모든 조건을 충족한 1개 후보도 진행 가능하다. 첫 정상 응답만으로 전체 G2 통과를 결정하지 않는다.
- 아래 PowerShell 검사에서 실행표와 기록지 14단계 순서, OpenAPI 3개 경로와 필드, 예상 비용, 80개 경계 조합과 문서 링크를 확인했다. 계산과 조건식은 기획 규칙의 독립 모의 검사다. 실제 API나 경로 필터 구현을 실행한 결과는 아니다.

~~~powershell
@'
from pathlib import Path
import json,re
from itertools import product
read=lambda p:Path(p).read_text('utf-8-sig')
r=read('planner/A30_RUNBOOK.md')
t=read('planner/G2_RESULT_TEMPLATE.md')
ids=['P0'+str(i) for i in range(1,9)]+['S'+str(i) for i in range(1,7)]
for s in (r,t):
 assert re.findall(r'^\| (P0\d|S\d)\b',s,re.M)==ids
api=json.loads(read('shared/contracts/openapi.json'))
for method,path in [('GET','config'),('POST','places/search'),('POST','recommendations')]:
 url='/api/v1/'+path
 assert method.lower() in api['paths'][url] and method+' '+url in r
schemas=api['components']['schemas']
for k in ('ConfigResponse','PlaceSearchRequest','RecommendationRequest'):
 assert all(f in r for f in schemas[k]['required'])
for k,fields in [('Place','label coordinate'),('RecommendationResponse','status partial warnings data_mode')]:
 assert set(fields.split())<=schemas[k]['properties'].keys()
assert [3+3*20,13*63,14*63]==[63,819,882]
assert all(v in r for v in ['6.3','81.9','88.2','1,440','2,160'])
valid=lambda s,a,b,g,d:1440<=s<=2160 and max(a,b)<=100 and g<=20 and d<=80
cases=product([1439,1440,1800,2160,2161],[100,101],[100,101],[20,21],[80,81])
assert [c for c in cases if valid(*c)]==[(s,100,100,20,80) for s in (1440,1800,2160)]
assert all(Path('planner',p).exists() for p in re.findall(r'\]\(([^)]+\.md)\)',r+t))
print('PASS 14 steps, 3 endpoints, fields, budget, 80 boundary cases, links')
'@ | python -X utf8 -
~~~

현재 시작 보류. 기획은 당일 출구 접근과 사용 목적·승인 예산을, 개발은 키 단위 발송 간격·중단 수단과 비식별 정산을, 디자인은 검색 전 고지와 지도 출처를 확인해야 한다. 현장·브라우저·실제 계정·외부 호출·비용 차감은 미검증이다.

## 2026-12-27 — A30 시작 전 구현 증거 점검

[준비 상태와 역할별 우선순위](A30_READINESS.md)를 작성했다. GitHub 브랜치 HEAD와 로컬 커밋을 대조했다. 기획 8051b9a, 통합 24c14e8, 디자인 97a4eec, 개발 a8ba7c9 기준이다. GitHub Actions 실행 51995398045의 validate 및 Chrome E2E and loopback HTTP smoke 단계 성공을 직접 조회했다. 이전 개발 로그의 기준 커밋 조회와 검사 대상이 다르다.

- 수동 검토. 개발 IMPLEMENTATION_LOG와 app.py·providers.py·test_api.py·browser_e2e.py, 디자인 IMPLEMENTATION_LOG 및 두 화면의 app.js·index.html을 비교했다. 화면을 제공하는 경로와 모의 키 사용 범위를 추적했다. 프로세스 유입 제한으로 키 단위 발송 제어를 입증할 수 없고 첫 검색 이후의 상세 출처가 사전 고지를 대신할 수 없어 P05·P07을 미충족으로 정했다.
- P01~04·06·08은 실제 회차·현장·계정·배포 환경 증거가 남아 확인 대기다. 저장소에 없는 승인이나 비밀 설정의 존재 여부를 추정하지 않았다. 기획은 사용 조건, 개발은 발송 제어, 디자인은 최초 고지를 우선한다.
- 아래 PowerShell 검사는 세 역할 커밋을 함께 보유한 로컬 저장소에서 통과했다. ID 순서와 판정 수, 두 빌드의 화면 차이, 입력·서버 코드 표식과 미실행 양식 14행을 확인했다. 문자열 검사 결과는 동작 검사를 보완하는 자료다.

~~~powershell
@'
from pathlib import Path
import re,subprocess
def git(*args):
 return subprocess.check_output(['git',*args]).decode()
read=lambda f:Path('planner/'+f+'.md').read_text('utf8')
rows=lambda s:re.findall(r'^\| (P0\d) \| ([^|]+) \|',s,re.M)
a=rows(read('A30_READINESS'))
assert [x for x,y in a]==[x for x,y in rows(read('A30_RUNBOOK'))]==['P0'+str(i) for i in range(1,9)]
assert [x for x,y in a if y=='미충족']==['P05','P07'] and sum(y=='확인 대기' for x,y in a)==6
assert not git('diff','--name-only','24c14e8','a8ba7c9','--','developer/frontend')
assert not git('diff','--name-only','24c14e8','97a4eec','--','designer/prototype')
for f in ('app.js','index.html','styles.css'):
 d=git('show','97a4eec:designer/prototype/'+f)
 r=git('show','a8ba7c9:developer/frontend/'+f)
 assert d!=r
 if f!='styles.css':
  assert all(x not in d+r for x in ('독일','5주','공개 장소'))
 if f=='app.js':
  assert all('setTimeout(searchNow, 320)' in s for s in (d,r))
app=git('show','a8ba7c9:developer/backend/app.py')
assert all(x in app for x in ('ProcessRateLimit','create_task(provider.round_trip','bool(key)','StaticFiles'))
assert read('G2_RESULT_TEMPLATE').count('| 보류 | 미실행 |')==14
print('PASS P01-P08, 2 gaps, 6 pending, runtime and prototype comparison, 14 blank rows')
'@ | python -X utf8 -
~~~

신규 브라우저·실서버·공급자 호출과 현장 확인은 수행하지 않았다. 첫 검색 보류를 유지한다. 개발·디자인 코드와 공유 계약은 변경하지 않았다.

## P05·P07 미충족 해소 요청 및 재검증 설계

[담당자별 요청서](A30_P05_P07_REQUEST.md)와 [재검증표](A30_P05_P07_QA.md)를 준비 상태 문서에 연결했다. GitHub 통합 HEAD 410a6bb에서 개발 PR #4 병합을 확인했다. 개발 a8ba7c9와 디자인 97a4eec의 화면 차이는 남았다. 별도 개발 작업 91a0706의 서울광장 검사는 장소와 실행 경로가 달라 서울숲 A30 증거에서 제외했다.

- 결정 근거. 입력 중 320ms 정지 후 검색하면 공개 장소를 완성하기 전에 외부 요청이 나갈 수 있다. 파일럿에서는 명시적으로 검색한 뒤에만 전송하도록 요청했다. 검색과 순환을 같은 키 한도로 다루고 기한을 넘긴 작업은 폐기한다. 모의 100ms 지연에서 검색 0ms, 순환 1000·2000·3000ms, 마지막 응답 3100ms로 가정하면 추천 대기 포함 3000ms다. 실제 지연은 미측정이다.
- 운영 중단과 사용자 취소를 구별했다. 중단은 같은 키의 신규 발송을 막고 취소는 해당 작업을 정리한다. T04~T06은 화면과 공급자 경계 양쪽의 증거가 필요하다. 결과물은 담당자가 참조할 문서에 한정했다.
- 아래 PowerShell 검사에서 수용 기준 9개, 시험 10개, 미실행 행 10개, 문서 링크, 모의 경계 산술과 기준 커밋의 타임아웃·입력 코드 표식을 대조했다. PASS는 문서 정합성에만 해당한다.

~~~powershell
@'
from pathlib import Path
import re,subprocess
read=lambda n:Path('planner/A30_P05_P07_'+n+'.md').read_text('utf8')
r,q=map(read,['REQUEST','QA'])
ids=['T%02d'%n for n in range(1,11)]
rows=re.findall(r'^\| (P0[57]-\d) \| [^|]+ \| ([^|]+) \|$',r,re.M)
assert [i for i,_ in rows]==['P05-'+str(n) for n in range(1,6)]+['P07-'+str(n) for n in range(1,5)]
s=lambda p:{x for i,v in rows if i.startswith(p) for x in v.split(', ')}
assert s('P05')==set(ids[:7]) and s('P07')==set(ids[3:6]+ids[7:])
assert re.findall(r'^\| (T\d+) \|',q,re.M)==ids*2
assert q.count('| 미실행 |')==10
assert all(Path('planner',p).is_file() for p in re.findall(r'\]\(([^)]+\.md)\)',r+q))
assert 3+3*20==63 and 62<63 and 980+20==1000<981+20
assert 999<1000 and 3100-100<4500
git=lambda *args:subprocess.check_output(['git',*args]).decode()
a=git('show','410a6bb:developer/backend/app.py')
assert all(x in a for x in ('create_task(provider.round_trip','RECOMMENDATION_DEADLINE_SECONDS = 4.5','SEARCH_DEADLINE_SECONDS = 3.0','some_candidates_unavailable'))
assert 'setTimeout(searchNow, 320)' in git('show','410a6bb:developer/frontend/app.js')
print('PASS 9 criteria, 10 scenarios, 10 rows, links, fixture arithmetic, source markers')
'@ | python -X utf8 -
~~~

실행본 변경·브라우저 재검·실제 키 사용·외부 API 호출은 수행하지 않았다. P05·P07 미충족과 첫 검색 보류를 유지한다. 개발·디자인 작업 후 기획이 같은 실행본의 증거를 대조해 회차별 판정을 갱신한다.

## 2026-12-27 — P05·P07 모의 재검증 01

[시험 결과와 재개 조건](A30_RECHECK_01.md)에 실행본과 디자인 시안의 차이를 기록했다. GitHub HEAD를 확인하고 아래 명령으로 로컬 대상과 대조했다. 기획 작업 트리 루트에서 실행했다. ../pw는 기존 Playwright 패키지 위치다. 브라우저 검사는 정적 화면과 앱 요청을 시험 호스트에서 가로채며 공급자 연결은 모의 전송으로 대체한다.

~~~powershell
git diff --name-only 410a6bb a8ba7c9 -- developer
git diff --name-only 410a6bb 97a4eec -- designer/prototype
git diff --name-only 410a6bb 91a0706 -- developer
$env:PYTHONPATH="../pw;../gilmate-dev"
python -B planner/a30_recheck.py api
python -B planner/a30_recheck.py browser runtime ../gilmate/designer/prototype
~~~

두 세션 시험 추가 중 검사 스크립트의 컨텍스트 선언 오류를 고친 뒤 API 검사를 재실행했다. 두 검사 명령의 종료 코드 0은 관찰 완료를 뜻한다. 기준 충족은 관찰값으로 별도 판정했다. 순환 동시 발송, 한도 미상 검색 허용, 429 직후 검색, 한글 조합 중 검색과 고지 누락을 확인했다. 오류 응답 구분은 정상이나 만료된 대기열 검사는 불가능해 T07은 보류했다. 9개 시험에서 필수 조건 위반을 확인했다. 실행본에서 시안의 카드 초점 복귀를 재현하지 못했다.

실제 공급자·현장·배포 서버·실제 계정 차감은 미검증이다. 모의 결과를 G2 실측으로 집계하지 않았다. 다음 회차에는 제어 가능한 시계·예산과 최종 실행본으로 누락 조건까지 재검한다.
