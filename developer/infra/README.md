# 인프라·릴리스·운영 runbook (구현 전)

## 환경 분리
| 환경 | 모드 | 조건 |
|---|---|---|
| local/dev | synthetic 허용(사용자가 가상 데이터임을 알 수 있어야 함) | 무키 mock으로 계약 테스트, 실제 사용자 데이터 금지 |
| staging | live 검증 필수 | 제한된 파일럿 지역, 별도 quota/secret, 동일한 데이터 정책. 실제 경로 검증 |
| production | live only | production 비밀은 별도 관리, synthetic·누락 provider config면 부팅/배포 실패 |

제안 빌드 설정: APP_ENV, DATA_MODE, ROUTING_PROVIDER, ROUTING_API_KEY, GEOCODING_PROVIDER, GEOCODING_API_KEY, ALLOWED_ORIGINS, REQUEST_DEADLINE_MS, PROVIDER_TIMEOUT_MS, MAX_PROVIDER_CALLS. 키 값/주소/사용자 좌표를 repo, 이미지, 로그에 넣지 않는다. 지도 타일 제한·attribution·CORS 정책 확인 전 운영 URL에 연결하지 않는다.

## 보호 및 CI
1. main 보호 및 PR 리뷰 정책은 공동 ADR 후 적용. 역할별 변경 경로/공용 계약 영향 확인.
2. 테스트 계획의 lint, 타입, 단위, contract validation(active schema 및 mock fixtures), provider mock failure, build, 브라우저 핵심 흐름을 PR에서 실행. 계약 변경 시 API 호환성 검토와 FE 타입 재생성 검증.
3. 의존성 및 secret 검사, 프런트 번들에 서버 API 키가 혼입되지 않았는지 검사. 테스트가 실제 비밀·실사용 위치를 요구하지 않도록 mock 사용이 기본.
4. 단계별 재현성을 위해 패키지 lockfile, 고정 런타임 버전, CI job 로그를 남긴다. 빌드 artifact는 커밋 SHA에 매핑한다.
5. GitHub Actions 및 호스팅 CI actual 설정은 팀 승인·실제 실행 환경·변경 권한 확보 후 구현. 미실행 CI를 성공으로 보고하지 않는다.

## 배포 흐름
- PR 승인 및 변경 사항/공용 계약 일치 → CI green → 동일 SHA로 immutable artifact 빌드 → staging 배포 → health + provider/read-only smoke + 모바일 E2E → 품질 검증 기록.
- staging 체크: 유효한 대표 보행 endpoint 추천, no_results, 429/timeout simulated, 지도/출처/위치 거절/수동 검색, 개인정보 로그 점검, 예상 P95 및 오류율 목표 비교.
- 운영 배포는 공개 제공자 이용약관, 데이터/키 정책, 스테이징 검증 결과, owner 승인 모두 확보 후 진행한다. 사전 승인 없이 production 변경 금지.
- 운영 health는 경량 생존 체크; 경로 e2e smoke로 별도 상태 확인. provider key 및 정책상 실제 호출 수의 가용성·쿼터를 확인한다.

## 관측성
- request_id·HTTP route 명(실제 URL query 제외)·status·duration·provider status family·retry count·validated route_count·partial/no_results reason을 허용 필드로 수집.
- 요청 body/raw 주소/좌표, route geometry, 사용자 고유 ID, 토큰·키, provider 비정상 응답 원문 기록 금지. access log·APM·프런트 오류 도구에도 동일 정책 적용.
- 서비스 지표: 추천 API P50/P95, status family 429/502/503/504, provider 호출 실패율 및 시간, no_results/partial 비율, 평균 유효 후보 수. 초기 PRD의 API P95≤5초는 목표이며 최소 50개 고정된 테스트 조건/시간대·지역 범위를 기록해 측정한다.
- 운영 경보 기준 예시(팀이 baseline 확인 후 확정): 10분 구간 요청 20개 이상에서 5xx 비율 5% 초과 또는 5회 연속 health/smoke 실패, 추천 P95>5초가 15분 이상 지속. 트래픽이 적으면 표본수와 개별 실패 수를 함께 표시하고 자동 차단/배포 전환에 미검증 수치 사용 금지.
- 정확 위치·민감 정보 부재 확인을 위한 로그 샘플은 합성 요청으로 감사. 원시 위치 보유에 기대는 장기 사용자 분석은 MVP 범위 밖.

## 롤백 runbook
- 장애 감지: 운영 담당자와 영향 범위를 확인, 새 배포 보류·알림. 진단용 request_id 및 status 중심 확인.
- 배포 버전 원인 추정 시 마지막으로 검증된 staging/production artifact SHA와 설정을 식별, 이전 Web/API 호환 버전을 **함께** rollback(계약 변경으로 버전 불일치 방지).
- 이전 버전을 재배포/트래픽 전환 후 health+smoke+대표 경로 품질·HTTP 오류율을 확인. 사용자 요청 승인과 운영 안전 체크 후 실제 조치.
- 제공자 자체 장애가 원인이라면 정상 코스가 없는 동안 공급자 오류로 표시하며 synthetic/직선 경로로 운영 대체 금지.
- 롤백 작업의 commit SHA, 시각, 원인/영향, 재검증 상태, 후속 수정 PR, 알림 기록. 저장소에 실제 사고가 없는 경우 runbook 테스트를 실제 장애 기록으로 꾸미지 않음.

1차 리뷰 시점에는 문서만 작성했다. 2차 프로토타입 구현에서 실행 스크립트/CI 명세를 추가했으며 실제 배포 공급자·staging/production·운영 보안·롤백은 미검증이다.

## 프로토타입 구현 단계 (v0.3)

- 로컬 데모: 저장소 루트에서 PowerShell로 `.\developer\infra\run_demo.ps1` 실행 후 http://127.0.0.1:8000 접속. Python 의존성 설치가 선행되어야 한다.
- 기본 모드 synthetic: 가상 지점과 가상 경로를 명시적으로 표시하는 개발용 데모. 실제 산책 안내 불가.
- live 모드: GILMATE_MODE=live, GRAPHHOPPER_API_KEY 설정 후 별도 실경로 검증. 실제 키는 서버 실행 환경에서만 전달한다.
- 운영 환경 GILMATE_ENV=production의 synthetic 모드는 차단한다. 실제 환경·공급자 이용조건·경로/성능 검사 완료 전 배포하지 않는다.
- .github/workflows/ci.yml은 계약 검사, Python backend 테스트, JavaScript syntax 확인을 포함한다. Workflow 작성과 GitHub Actions 실행 완료를 구별한다.
