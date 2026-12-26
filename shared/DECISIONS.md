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
