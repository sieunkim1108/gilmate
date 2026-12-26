# GilMate 개발 인수인계 · integration-v1

기준은 feat/mvp-prototype의 96f602b이다. 개발 브랜치는 developer/integration-v1이다.
기존 API와 화면은 유지했다. 테스트용 도구는 런타임 의존성에서 분리했다.

## 재현과 결과

저장소 루트에서 Python 3.11 가상 환경과 설치된 Chrome을 사용한다.
새 환경에서는 아래 두 설치 명령부터 실행한다. Node는 CI와 동일한 22를 권장한다.

```powershell
python -m pip install -r developer/backend/requirements.txt
python -m pip install playwright==1.66.1
$env:GILMATE_ENV = 'test'
$env:GILMATE_MODE = 'synthetic'
python shared/contracts/verify_contract.py
python -m pytest developer/backend/test_api.py -q
node --check developer/frontend/app.js
python developer/infra/smoke_test.py --in-process
python -m developer.infra.browser_e2e
```

| 검사 | 로컬 결과 |
|---|---|
| 계약 / API | 20개 / 57개 통과. pytest 및 OpenTelemetry 관련 의존성 경고 2개 |
| JS 구문 | 로컬 Node 6.14.0 종료 코드 0. CI 버전과 다름 |
| 스모크 | ASGI 17개, Uvicorn 루프백 HTTP 17개 통과. 20·30·45·60분, 잘못된 시간, 미지원 좌표 포함 |
| Chrome 390×844 | 데모 출발지 검색 → 선택 → 추천 응답과 카드 수 비교 → 도식 표시 → 목록 복귀 통과. 키 없는 live 모드의 재시도 표시와 검색·추천 차단 통과 |

도식은 캔버스 노출 및 오류 표시 여부만 확인했다. 실제 기기, 픽셀 정확도, 지도 타일, 실경로는 미검증이다.
기준 SHA의 GitHub Actions 조회에서 pull_request와 workflow_dispatch 실행은 각 0건이었다.
PR #4에서 CI의 ASGI 검사 뒤에 Playwright 설치와 러너의 Chrome 버전 확인을 추가했다.
Chrome E2E and loopback HTTP smoke 단계는 위 마지막 명령을 E2E_CHANNEL=chrome으로 실행한다.
HTTP 검사 또는 브라우저 시나리오가 실패하면 validate 작업도 실패한다. API 키는 필요 없다.

## 문제 해결 기록

- 이전 세션의 8000 포트 접속 시간 초과 원인은 확정하지 못했다. 새 검사는 같은 프로세스에서 127.0.0.1의 빈 포트를 먼저 확보하고 Uvicorn 준비를 최대 10초 기다린다. HTTP 검사에서 루프백만 프록시를 우회하며 종료 시 서버를 정리한다. 재발하면 ASGI 검사로 앱 오류를 먼저 구분하고 수동 실행 시 별도 터미널에서 run_demo.ps1 실행 상태와 /health 응답을 확인한다.
- Playwright 모듈 부재는 별도 테스트 경로에 설치해 해결했다. Chrome이 없는 환경에서는 python -m playwright install chromium 실행 후 PowerShell에서 $env:E2E_CHANNEL = 'chromium'으로 지정한다. 이 대체 경로는 미검증이다.
- 기존에는 prod 등 오타가 staging/production 차단을 우회했다. app.py에서 development, test, staging, production만 허용한다. test_api.py에 prod, stagng, 공백 거부를 추가했다. 환경 변수 자체가 없으면 기존 기본값 development이므로 배포 설정에 명시한다.

## 배포 절차와 복구 계획 (미실행)

1. 개발 PR 리뷰 및 CI 통과 후 배포 승인을 받는다. GraphHopper 이용·표시 조건, 비용, 데이터 전송 고지와 좌표·검색어·키 로그 제외를 검토한다. 이번 변경은 외부 경로 호출, 지도 SDK, 제3자 코드 복사 없이 진행했다.
2. 승인된 동일 커밋의 developer/backend와 developer/frontend를 함께 패키징한다. 런타임에는 backend/requirements.txt만 설치한다. GILMATE_ENV=staging, GILMATE_MODE=live를 지정하고 GRAPHHOPPER_API_KEY는 서버 비밀 저장소에서 주입한다. 프록시와 오류 추적에서도 요청 본문과 공급자 URL을 기록하지 않는다.
3. 동일 호스트의 HTTPS 프록시 뒤에서 저장소 루트 기준으로 다음 명령을 실행한다. 현재 요청 제한은 프로세스별이므로 단일 워커 기준이다.

```sh
python -m uvicorn developer.backend.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

4. GET /health의 status=ok, GET /api/v1/config의 data_mode=live와 live_ready=true, 루트 정적 화면을 확인한다. live_ready는 키 설정만 의미한다. 합성 전용 smoke_test.py를 live에 연결하지 않는다. 승인된 공개 장소로 검색·도보 추천·복귀점·오류 처리와 로그 비노출을 확인하고 planner/PILOT_PLAN.md 기준으로 기록한다.
5. 파일럿 검증과 운영 승인 후 같은 빌드를 production 환경과 운영 비밀로 승격해 4단계를 반복한다. 설정 불일치, 경로 이상, 오류 급증 시 트래픽을 차단하고 직전 검증 빌드와 설정으로 복구한 뒤 다시 확인한다. 첫 배포라면 비공개 상태를 유지한다. 합성 데이터로 대체하지 않는다.
