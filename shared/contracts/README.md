# 공통 API 계약 v0.3.0 — MVP 프로토타입 반영

계약의 단일 원본은 openapi.json이다. MVP 구현 전에는 계약 변경을 쉽게 할 수 있지만 구현 후에는 영향받는 역할 검토와 호환성 검토가 필요하다.

## 변경 요약

| 항목 | 이전 v0.1 | 검토 후 v0.2 |
|---|---|---|
| 장소 검색 | GET q query | POST JSON body q, 검색어·요청 body 로그 금지 |
| 결과 부족 | no_results 및 message | no_results.reason; 미지원 지역/적합 경로 없음 구분 |
| 일부 성공 | 구분 없음 | ok + partial:true + warnings; 유효한 후보만 반환 |
| 외부 실패 | 주로 503 | 502 공급자 응답 오류, 503 불가, 504 타임아웃, 429 서비스 제한 + Retry-After |
| 출발지 차이 | 별도 정보 없음 | start_offset_meters/end_offset_meters/return_gap_meters; 직선거리, 접근 동선 제외 |
| 선호 | 근거 구조 | 공원·완만함 각각 verified/not_present/unknown; 확인된 주장에는 출처와 상세 필수 |
| 추천 설명 | template/ai | P0는 template, 생성형 AI의 연동은 별도 후기 범위 |
| 테스트 모드 | synthetic 식별 | 장소 검색 및 추천 단계 synthetic/live 구분; 운영에서 synthetic 결과 금지 |

## 잠정 정책과 검증 범위

- 목표 전체 코스 시간 ±20% inclusive, 자동 완화 없음.
- 요청점→geometry 양끝 각각 최대 100m, geometry 양끝 간 최대 20m는 파일럿 검증을 위한 초기 정책값이다. 연결 보행 가능성은 이 거리로 보장하지 않는다.
- 거리와 소요 시간은 경로 본체만; 요청 위치에서 경로로 이동하는 접근 동선은 미포함. 프런트는 없는 연결선/시간을 생성하지 않는다.
- 왕복은 공급자의 두 방향 실제 도보 응답으로 구성, 경로 좌표 단순 reverse 금지.
- 실제 경로 연속성과 보행 모드, 데이터 제공자의 수치 일치, 중복 후보 판단, 지역 지원 여부는 서버 런타임 및 파일럿 검증 대상이다. 스키마 검증만으로 확인할 수 없다.
- 요청 좌표나 검색어를 응답에 불필요하게 에코하지 않고 서버/분석/오류 로그에 저장하지 않는다. 공급자 전달은 이용 전 안내 및 약관 검토 필요.

## 정적 검증 실행

`python shared/contracts/verify_contract.py` (repo root 기준).
Python 표준 라이브러리만으로 사용하는 제한된 스키마 규칙·참조·fixture·대표 의미 조건을 검사한다. 범용 OpenAPI 검증기는 아니다.
실제 공급자 연결·도로 연속성·서버·브라우저·인프라·CI는 아직 구현 또는 실행하지 않았다.

## v0.3 추가
GET /api/v1/config는 data_mode 및 live_ready를 반환한다. live_ready는 live 모드의 서버 키 설정 여부이며 실제 공급자 승인·경로 품질 또는 배포 준비를 뜻하지 않는다.
프런트에서 이 정보가 확인되기 전에는 synthetic/live 모드를 추정하지 않고 요청 UI 준비 상태를 표시한다. 실제 모드와 가상 모드의 결과를 섞지 않는다.
v0.2 기능·상태 계약은 유지한다. v0.3 focused checker는 config fixture를 추가하여 검사한다.
