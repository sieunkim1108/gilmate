# GilMate (길메이트, 가칭) — 산책 루트 추천 MVP

한 줄 소개: 출발 위치, 가능한 시간, 선호하는 분위기를 선택하면 실제 보행 가능한 산책 코스를 비교하고 지도로 확인하는 서비스.

**상태:** MVP 프로토타입 v0.3. 로컬 synthetic 모드와 선택적 live adapter, 공통 API 계약, 역할별 리뷰 기록. 실제 데이터 및 공개 배포는 검증 전이다.


## 로컬 프로토타입 실행

저장소 루트에서 Python 3.11 이상의 개발 환경을 사용한다. 별도 Node/npm 빌드가 필요 없는 정적 HTML/CSS/JS와 FastAPI 방식이다.

```powershell
python -m pip install -r developer/backend/requirements.txt
$env:GILMATE_MODE = "synthetic"
$env:GILMATE_ENV = "development"
python -m uvicorn developer.backend.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

브라우저에서 http://127.0.0.1:8000 접속 → 데모 장소 검색("데모") → 가상 출발점 선택 → 목표 시간 및 선호 선택 → 가상 코스 비교/경로 도식 열람.
가상 데이터는 실제 산책에 이용할 수 없다. 실제 사용자 위치를 데모 API에 입력하지 않는다.

검사:

```powershell
python shared/contracts/verify_contract.py
python -m pytest developer/backend/test_api.py -q
# 소켓 없이 API + 정적 파일 검증
python developer/infra/smoke_test.py --in-process
# 별도 터미널에서 서버 실행 후
python developer/infra/smoke_test.py
```

실데이터 실험은 GraphHopper 키, 이용조건과 개인정보 정책 확인 후 별도 단계에서 수행한다. `GILMATE_MODE=live`와 서버 환경변수 `GRAPHHOPPER_API_KEY`를 설정해야 하며, 비밀키는 절대 코드・Git・프런트엔드에 저장하지 않는다. 실제 지도 타일, 한국 도보 데이터 품질 및 왕복 fallback, 공원/경사 데이터는 후속 검증 대상이다.

구현 단계 및 리뷰 이력: shared/IMPLEMENTATION_LOG.md, planner/PILOT_PLAN.md, developer/backend/IMPLEMENTATION_LOG.md 및 designer/IMPLEMENTATION_LOG.md.
## 협업 시작하기

1. `planner/PRD.md`의 문제 정의와 MVP 범위를 팀이 확정한다.
2. `designer/UX_SPEC.md` 및 `designer/UX_COPY.md`로 모바일 중심 화면을 설계한다.
3. `developer/ARCHITECTURE.md`와 `shared/contracts/openapi.json`을 검토해 공통 규격을 확정한다.
4. 각 역할을 자기 브랜치에서 진행하고 Pull Request로 검토한다.
5. 지도·보행 경로의 실제 데이터와 배포 환경이 확정되면 통합한다.

## 작업 소유권

| 폴더 | 소유자 | 산출물 |
|---|---|---|
| planner/ | 기획자 | PRD, 백로그, 수용 기준 |
| designer/ | 디자이너 | UX 흐름, 카피, 디자인 토큰, 프로토타입 |
| developer/ | 개발자 | 프론트엔드, 백엔드, 인프라, 테스트 |
| shared/ | 3명 공동 | API 계약, 공통 데이터, 의사결정 |
| .github/ | 공동 | 리뷰 및 배포 절차 |

## 통합 원칙

- 실제 도보 경로 데이터가 추천의 근거다. 초기 MVP는 규칙 기반 설명을 사용하고 생성형 AI는 후속 기능으로만 검토한다.
- 위치 권한을 거절해도 수동 출발점 지정이 가능해야 한다.
- 확인되지 않은 보행 가능 여부, 안전성, 길의 분위기를 확정적으로 표시하지 않는다.
- 타 서비스의 기능 패턴은 연구하되 시각 디자인·브랜드·소스 코드를 무단 복제하지 않는다.
- 개발 환경에서는 가상 데이터만 사용하고 실제 데이터/예시 데이터를 명확히 구분한다.

## 현재 미결 사항

- 파일럿 지역, 지도/라우팅 제공자, 배포 플랫폼

## 품질 리뷰 기록

- planner/REVIEW_LOG.md — 기획 검토, 문제·질문·합의·변경
- designer/REVIEW_LOG.md — UX 및 카피 검토, 교차 피드백
- developer/REVIEW_LOG.md — API/경로/서버/검증 설계 리뷰
- shared/QUALITY_REVIEW.md — 3역할 통합 결정, 테스트 증거 및 미결
- shared/DECISIONS.md — 설계 변경 이력

공통 계약의 focused fixture 검사: `python shared/contracts/verify_contract.py` (저장소 루트에서 실행).
이 검사는 합성 fixture와 계약의 일부 정책을 확인하며 실제 경로, API 서버, 브라우저 동작, 배포를 검증하지는 않는다.
