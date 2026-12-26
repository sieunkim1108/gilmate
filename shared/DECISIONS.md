# 공통 의사결정 기록

| ID | 결정 | 상태 |
|---|---|---|
| ADR-001 | 제품 목적은 짧은 생활권 산책 코스 추천 | 제안 |
| ADR-002 | 세 역할의 폴더 소유권 분리, 공유 계약 검토 필수 | 제안 |
| ADR-003 | React/TypeScript + FastAPI, 외부 지도/라우팅 어댑터 | 제안 |
| ADR-004 | MVP는 규칙 기반 설명, AI는 선택적 후속 확장 | 제안 |
| ADR-005 | 계정 및 위치 이력 미저장 | 제안 |
| ADR-006 | 파일럿 지역, 라우팅/지도 제공자 | 미결 |

## 참고 서비스 및 디자인 리서치
- Komoot — https://www.komoot.com/help/routeplanner : 출발/경유/도착 위치 편집 패턴.
- Footpath — https://play.google.com/store/apps/details?id=com.halfmilelabs.footpath : 지도 위 거리 확인과 도보 코스 탐색 패턴.
- GraphHopper Maps — https://www.graphhopper.com/maps-route-planner/ : 대안 경로와 설명 가능한 지형 정보.
- GraphHopper open-source engine — https://github.com/graphhopper/graphhopper : 기술 후보, Apache-2.0 및 적용 범위·지도 데이터 정책 검토.
- Impeccable — https://github.com/pbakaus/impeccable : 사용성/디자인 비평 및 감사.
- Hallmark — https://github.com/Nutlope/hallmark : 핵심 과업 중심의 독자적 화면과 브라우저 검토.
- Humanizer — https://github.com/blader/humanizer : 사람에게 자연스러운 문장. 한국어 UX 맥락에 맞게 수동 검토.

## 벤치마킹 절차
1. 공개 자료에서 기능과 사용자 문제를 조사한다.
2. 기능별 입력, 결과, 오류, 제약을 분해한다.
3. 구별되는 정보 구조와 자체 디자인을 설계한다.
4. 공개 코드 활용은 라이선스와 NOTICE/출처 조건을 확인하고 필요한 범위만 사용한다.
5. 실제 결과 화면, 운영 안정성, 수용 기준으로 비교·검증한다.

유명 서비스의 독자적인 화면·브랜딩·사진·코드를 그대로 복제하지 않는다.

## 1차 품질 교차 검토 — 합의된 초안 (2026-12-26)

다음은 기획자·디자이너·개발자의 검토 및 통합 검토에서 합의한 **설계 초안**이다. 서비스 구현, 운영 성능 또는 실제 제공자 검증이 완료되었다는 뜻이 아니다. PR 검토 후 확정한다.

| ID | 변경된 결정 | 근거 및 검증 조건 |
|---|---|---|
| ADR-008 | 산책 시간은 전체 코스 목표 시간, ±20% inclusive. 자동 완화 없음 | 사용자의 시간 해석 차이 제거; 목표 초과는 차이 표기 |
| ADR-009 | 단일 선호는 필터가 아닌 순위 힌트. verified만 가점, unknown/not_present 구별 | 결측으로 특성을 꾸미거나 유효한 기본 코스를 숨기지 않음 |
| ADR-010 | 양끝 스냅거리 각 ≤100m, 양끝 간 ≤20m; 파일럿 검증 전 잠정값 | 지리적 거리만 확인되는 기준; 실제 접근 보행 가능성 보장 금지 |
| ADR-011 | 도보 제공자의 실제 좌표·수치가 추천 근거. 왕복 양방향 독립 조회, 유사도 기준 잠정 | 단순 역순 복제·직선 경로·근거 없는 fallback 금지 |
| ADR-012 | 결과 없음·부분 성공·HTTP 오류 상태를 구분 | 실제 유효 후보가 있을 때만 부분 성공, 실패를 빈 결과로 위장하지 않음 |
| ADR-013 | 장소 검색 POST JSON body. 좌표·검색어·body 미로깅, 제공자 전송 사전 고지 | URL/프록시/분석서비스 노출 감소; 실제 인프라 로그는 운영 전 점검 |
| ADR-014 | 화면에 실제 경로 시작/복귀점, 요청 출발점, 접근 이동 미포함 명시 | 거리를 혼동하지 않고 없는 연결선을 표시하지 않음 |
| ADR-015 | P0 설명은 검증 가능한 템플릿; 생성형 AI는 별도 후속 확장 | 외부 AI 장애가 핵심 추천을 막지 않도록 함 |
| ADR-016 | OpenAPI v0.2 계약과 역할별 수용 기준, 합성 fixture 검사 | 스키마 검사와 운영 경로/브라우저 테스트 구분 |

상세 대화·반영 내역 및 검증 결과: QUALITY_REVIEW.md와 역할별 REVIEW_LOG.md.

## 2차 구현 단계 — 개발 환경 및 제공자 선택

| ID | 결정 | 상태 |
|---|---|---|
| ADR-017 | GraphHopper Directions를 live adapter의 1차 후보로 사용. 공식 문서의 foot profile·round_trip·geocode 확인 | 실제 API 키/서울 지역·이용조건·데이터 품질·비용 검증 전 |
| ADR-018 | npm 사용 불가 환경에서 정적 HTML/CSS/JavaScript + FastAPI로 실행 가능한 초기 프로토타입 구현. React/TypeScript 제안은 후속 환경에서 검토 | 프로토타입 한정 |
| ADR-019 | synthetic와 live를 명시적으로 분리. 가상 경로는 개발 테스트만, 실사용 위치 사용 금지. production에서 synthetic 차단 | 개발·테스트 계획 및 구현 단계 |
| ADR-020 | v0.3 GET /api/v1/config로 모드 및 키 설정 여부 전달. 키 자체는 절대 응답 금지 | 계약 반영 |
| ADR-021 | 지도 타일/SDK 제공자 미확정이므로 실제 지도처럼 위장하지 않는 path geometry 도식 사용. 완성형 실제 지도 표시는 후속 | 프로토타입 한정 |

참조: https://docs.graphhopper.com/openapi/routing , https://docs.graphhopper.com/guides/map-data-and-routing-profiles , https://docs.graphhopper.com/openapi/geocoding .
