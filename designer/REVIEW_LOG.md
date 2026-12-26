# 디자이너 하위 세션 품질 개선 기록 — 2026-12-26

## 범위 및 참여

- 작업자: Designer Agent. 검토자: Planner Agent, Developer Agent, 통합 담당 Root.
- 검토 대상: 기존 `designer/UX_SPEC.md`, `designer/UX_COPY.md`, `planner/PRD.md`, 공통 `openapi.json` 및 `shared/DECISIONS.md`, 소유권 규칙.
- 결과 문서: UX 설계 명세 v0.2, UX Writing v0.2, UX QA 체크리스트. 본인 폴더만 변경했다.
- 이 기록은 실제 에이전트 메시지 교환의 해석·요약이며, 가상의 회의록 또는 실제 사용자 관찰 데이터가 아니다.

## 라운드 1 — 초안 critique 및 교차 질문

| 검토 항목 | 변경 전 문제 | 질문·제안 | 협의 결과 |
|---|---|---|---|
| D01 시간 | `얼마나 걸을까요?`가 목표/상한, 편도/전체를 구분하지 못함 | Designer → Planner: 전체 목표인지 초과 불가 시간인지 결정, 초과 후보 강조 요청 | Planner 답변: 전체 목표 시간으로 통일, ±20% 범위(초안), 목표보다 긴 후보 실제 예상치와 차이 표시. Root 확인: 전체 코스 예상 시간 명확히. 상한처럼 설명하지 않음. |
| D02 선호·근거 | 공원/완만함은 선택하지만 결과가 실제 확인인지 미확인인지 문구 불충분 | Planner → Designer: 선호가 순위 힌트이고 unknown/미충족을 구분할 수 있는지 질문. Designer: 단일 선택, verified/not_present/unknown 표시 제안 | Planner 동의: 3개 단일 선호, 복수는 후순위 후보. Root 후속: unknown 보너스 금지 및 not_present도 충분한 coverage와 출처/detail 필요. 데이터 결측을 미충족·충족으로 단정하지 않음. |
| D03 오류/비동기 | 대기·빈 결과·도중 취소·늦은 응답 구분 부족, 기존 결과 노출 위험 | Designer → Developer: 최신 요청 ID/세대와 취소, 검색/추천/지도 오류 분리 요구. Planner에도 정책 질문 | Developer 동의: 검색/추천 늦은 응답 무시, 실제 빈 결과/공급자 오류 분리, 유효 후보가 일부만 있으면 부분 결과 표시. Root가 공통 상태 계약 개정 수용. |
| D04 지도 | 경로와 시간·거리·근거가 같은 코스인지, 순환/왕복 및 원출발점 차이가 불명확 | Designer → Planner/Developer: 선택 route.id 단일 원본, 카드 전체 시간·거리·유형, 상세 출처 및 현장 미검증 고지를 제안 | 양측 동의. Developer가 geometry 첫·끝점과 요청 start의 스냅 차이 및 접근 직선이 가짜 길로 보이는 문제 제기. 구체 답변은 라운드 2 기록. |
| D05 독자성과 접근성 | 일반 디자인 방향은 있으나 색·타입·상태의 명확한 규격 및 검증 기준 없음 | Designer → Root: 실용적 지도 위주 독자 레이아웃, 토큰·대비·터치·포커스와 수용 기준 추가 | Root 지시: 지도 SDK 별도 오류 때도 선택 코스의 텍스트 시간·거리·출처·근거 유지. 브라우저 실제 검증은 미실시로 기록. |

## 라운드 2 — API/라우팅 설계와 UX의 양방향 조정

| 관련 메시지 흐름 | 실제 교환 내용(요약) | 합의/논의 결과와 산출물 |
|---|---|---|
| Developer/Planner/Root → Designer: API 상태 변경 | 장소 검색 POST body(주소·위치 query 로그 방지), no_results.reason 두 종류, 502/503/504/429, Retry-After, 일부 유효 결과 + partial/warnings, 전체 실패 + 0개는 오류. Designer는 부분 성공 때 유효 결과 유지 및 수동 재요청, 실제 평가 0개와 오류의 카피 분리로 회신 | `UX_SPEC.md` 상태 모델, `UX_COPY.md` C22~34, `UX_QA_CHECKLIST.md` UX-13~18에 반영. API 변경 자체는 Root 담당, 계약 개정 확인 후 코드 연결. |
| Developer → Designer: 원출발지와 실제 geometry 시작/끝점 | 원출발~실제 시작/끝 각각 ≤100m, 시작-끝 ≤20m 잠정 정책을 알리고 UI 처리 문의. Designer: 요청 위치(테두리 원), S 실제 시작(채운 원), E 복귀(사각/텍스트)와 범례, 두 지점 연결선을 그리지 않음, 직선거리 및 실제 보행 연결·시간 제외 안내 제안 | Root 채택: start_offset_meters, end_offset_meters, return_gap_meters 공통 계약에 반영 예정. `UX_SPEC.md` 상세/지도, C47~51, UX-11에 기록. 수치를 실제 접근 도보 시간·거리로 사용하지 않음. |
| Designer → Developer: 검색 위치·근거 | 동명 장소 구별 위해 신뢰 가능한 시/구/도로 포함 label, 역지오코딩 없이 현재 위치 또는 선택한 출발 위치 라벨 사용, 지도 선택 route.id 동기화, 검증 불가능 geometry 제외, evidence 구별, synthetic 차단, attribution 고정 위치를 문의 | Developer 동의. 공급자 원문의 신뢰 가능한 지역 정보만 정규화, 결측 임의생성 금지, valid route만 추천. 지도 SDK attribution은 이용조건 확인. Root는 synthetic 장소 후보도 실데이터처럼 운영 렌더 금지 및 not_present에 coverage 출처/detail을 추가 확인. |
| Planner ↔ Designer: 정책 문구 재검토 | `목표 시간`과 허용 범위(±20%)는 정책 초안, 최대 예산이 아님. 상세에 데이터 출처와 통행·안전 미보장 문구, 결과에는 짧은 시간 안내 제안 | Planner 동의. UX 카피에서 `완벽하게 안전한`, `정확히 30분` 등 근거 없는 보장 문구 금지. 단일 선호 설명도 구체화. |
| Root → Designer: 계약 최종 정합성 리뷰 | 초기 초안에서 evidence []를 unknown으로 표기했으나 개정 계약은 두 record 필수. 429 Retry-After도 계약상 필수라는 점 재확인 | 원시 provider []를 백엔드가 두 unknown으로 정규화, API [] 또는 필수 record 누락은 스키마 오류로 렌더 차단. Retry-After 누락/무효 시에만 방어적 제한 안내. UX_SPEC·UX_COPY·UX_QA 반영. |

## 변경 전후 요약 (문서 산출물)

| 파일 | 변경 전 | 변경 후 | 추적 기준 |
|---|---|---|---|
| UX_SPEC.md | 일반적인 색/배치·세 화면과 일부 상태 나열 | 세 화면의 입력/행동/응답 스테이트·ID 동기화, 지오메트리/스냅 의미, 데이터 상태/오류 처리 및 반응형·토큰·접근성 명세 | D01~D05 및 라운드 2 |
| UX_COPY.md | 기본 문장 17개 수준, 오류 문구 통합 | C01~56의 상태별 문구·동작·실제 값 기준, 선호·시간·위치·근거의 정확한 표현, 금지 문구와 개인정보 검증 선행 조건 | D01~D04 |
| UX_QA_CHECKLIST.md (신규) | 완료 조건이 추상적이며 체크 시나리오 없음 | UX-01~25, 우선순위·실행 상태·검증 방법 및 사용자 목표 | D01~D05 |

## 실제 실행·검증 및 한계

1. PowerShell로 기존 문서와 공유 OpenAPI 초안을 읽고, 상호 모호성을 검토했다. 이전 계약과 합의된 변경 간 차이는 Root에게 전달했다. 최종 공유 OpenAPI v0.2.0을 파싱해 장소 검색 POST 및 data_mode, 추천 응답 reason/partial/warnings, HTTP 상태(200/400/422/429/502/503/504), 3개 오프셋 필드, 필수 2개 Evidence record와 verified/not_present의 source/detail 조건을 확인했다. 실제 프런트 연결은 구현 후 검증한다.
2. 색상 대비 산식 검사: 상대휘도 `0.2126R+0.7152G+0.0722B`(sRGB 선형화), 대비 `(Lmax+0.05)/(Lmin+0.05)` 계산. text/bg 14.14:1, text/surface 15.07:1, secondary/bg 6.54:1, secondary/surface 6.97:1, on-primary/primary 6.76:1, primary/primary-subtle 5.89:1, error/surface 7.35:1, focus/surface 6.67:1, interactive-border/surface 3.87:1, interactive-border/bg 3.63:1. 선택한 토큰 쌍의 수학적 대비 검사만 했고 실제 렌더 WCAG 적합성을 판정하지 않았다.
3. Impeccable의 critique/audit/polish, Hallmark의 과업 중심·독자성, Humanizer의 짧고 자연스럽고 정확한 카피 원칙을 **수동 문서 검토**에 활용했다. 이번 리뷰에 외부 스킬 설치 또는 해당 전용 명령 실행은 없었다. 유명 서비스와 시각적으로 동일한 화면을 재현하지 않았다.
4. 실제 UI, 지도 SDK/라우팅 공급자, 스크린리더, 모바일·데스크톱 브라우저 감사, 사용자 테스트는 미실시. 명세만으로 통과라고 표시하지 않는다. UX_QA_CHECKLIST.md에서 향후 추적한다.

## 미결 사항 및 다음 세션

- 시간 선택 기본값, 파일럿 지역 및 도보 데이터 공급자, 지도/경로 데이터 attribution 문구·URL, 검색 label의 실제 제공 데이터 및 위치 데이터 공급자 처리 정책 확정.
- ±20% 시간·100m 스냅·20m 시작복귀 간격은 잠정 정책. 대표 지역 실제 길에서 도보 경로를 검사하고 사용자들이 목표 시간을 상한으로 혼동하는지 확인한다.
- 프런트 개발 후 UX-01~25를 테스트하고 각 결함의 재현/수정/재검증 결과 기록. 사용자 5명 중 4명 이상 무도움 완료 및 60초 이내 목표는 실제 측정 전 가설.
- 소유권: 디자이너는 `designer/` 산출물만 수정했다. 공유 API 변경과 GitHub 반영은 통합 담당 Root가 검토·수행한다.
