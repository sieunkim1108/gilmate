# GilMate — 2차 구현 및 품질 개선 기록 (MVP prototype v0.3)

일자: 2026-12-26 (한국 시간).
기준: 품질 리뷰 PR #1의 review/quality-v1, 커밋 4617cbffaaffb2f1704f1f2f405054f51525c0ec.
이번 구현 브랜치: feat/mvp-prototype. 검토 브랜치에서 분기해 연구/개발을 진행한다. main의 기존 초안은 유지한다.
이 문서는 실제 검토·구현·실행 결과를 기록한다. 실서비스 공개 및 실데이터 검증을 완료했다고 주장하지 않는다.

## Round 1 — 범위 확정 및 역할 분담

| 역할 | 이번 구현 산출물 |
|---|---|
| 기획자 | GraphHopper 후보 선택 근거, 파일럿 및 출시 전 검증 계획/AC, 데모 범위 |
| 디자이너 | 기존 UX v0.2를 실제 HTML/CSS/JS 프로토타입으로 제작, 지도/경로 도식 및 상태별 UX, 작업 기록 |
| 개발자 | FastAPI API, synthetic/live 모드, GraphHopper adapter, 경로 검증 및 상태 처리, 테스트와 작업 기록 |
| 통합 | 프론트엔드 통합, 공통 계약 v0.3 config, 실행 명령·CI, 통합 검증·GitHub 협업 기록 |

### 환경 확인 및 구현 결정

- Python 3.11.9, FastAPI, uvicorn, httpx, Pydantic, pytest 설치 확인.
- 터미널에서 Node v6.14.0 / npm 명령 미설치 확인. 기존 React/TypeScript/Vite 제안은 향후 전환 후보로 남기고 이번 실행 가능한 프로토타입은 외부 빌드 도구가 없는 정적 HTML/CSS/JS 및 FastAPI 동일 origin 방식으로 구현한다.
- API key가 제공되지 않아 실데이터 요청을 실행하지 못한다. synthetic 기본 모드는 실제 위치/실경로가 아니라 데모용 가상 지점 및 가상 도보 도식에 한정한다.
- 공식 문서상 GraphHopper의 OSM 기반 foot 프로필, round_trip 알고리즘 및 거리·seed 기능, 지오코딩을 구현 후보로 선택한다. 실제 제공자 데이터 범위·비용·라이선스·한도·attribution·국내 도보 품질은 아직 미검증이다.
  - https://docs.graphhopper.com/openapi/routing
  - https://docs.graphhopper.com/guides/map-data-and-routing-profiles
  - https://docs.graphhopper.com/openapi/geocoding

## Round 2 — 구현 중 역할별 대화 및 변경

1. 개발자가 synthetic 검색 결과를 '가상 출발점 · 데모 광장' (0,0)과 '가상 출발점 · 데모 정원' (0.01,0.01)으로 제안했다. 데모·가상·광장·정원·demo 검색어에서만 결과를 제공하고 실제 주소는 0건, 실제 사용자의 좌표를 요청하지 않는다.
2. 통합 담당이 같은 조건을 디자이너에게 전달했다. 특히 데모임을 첫 화면부터 표기하고 현재 위치 사용을 차단한다. 실제 모드에서는 사용자의 직접 요청 및 동의 후 현재 위치를 이용할 수 있게 설계한다.
3. GET /api/v1/config로 데이터 모드와 live_ready 상태를 전달한다. live_ready는 키 설정의 유무를 뜻하며 실제 라우팅 성공을 보장하지 않는다. mode가 다르거나 나중에 도착한 응답을 정상 데이터로 표시하지 않는다.
4. 지도 타일 제공자가 확정되지 않았으므로 WGS84 geometry 좌표를 투영한 경로 도식을 표시한다. 지도처럼 위장한 배경/접근 연결선을 만들어내지 않는다. 실제 지역에서의 길 안내에 사용해서는 안 된다.
5. 실제 구현, 테스트, 배포 성공을 분리해 기록하고 실키 없이 외부 경로에 대해 확인되지 않은 주장이나 파일럿 출시 승인을 하지 않는다.

## Round 3 — 정적 검사(초기)

- 공통 계약 v0.3.0으로 GET /api/v1/config 및 synthetic config fixture 추가.
- python shared/contracts/verify_contract.py: 종료 코드 0, 20개 PASS 줄. 실제 경로/서버/브라우저 검증 아님.
- .github/workflows/ci.yml은 백엔드 테스트, 공통 계약 검사 및 Node 22에서 프론트 JS 문법 검사를 계획한다. 실제 로컬 Node 6 환경에서는 최신 JS 빌드 도구와 CI를 실행하지 않았다.

## Round 4 — 구현과 통합 실행

(각 역할 구현 완료 후 실제 결과, 실패 및 수정 사항을 추가한다.)

