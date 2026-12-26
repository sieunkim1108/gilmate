# Fixture 규칙

- 모든 테스트 경로는 synthetic으로 표시되며 좌표는 실제 산책 코스가 아니다. 운영 화면은 fixture 반환을 차단한다.
- recommendation_request_synthetic.json: 30분 목표, 균형 선호.
- ok_synthetic.json / partial_synthetic.json: 구조 및 상태 검증용 가상 코스.
- no_results.json / unsupported_area.json: 실패와 구별되는 0개 결과.
- timeout_error.json: HTTP 504 응답 본문 예시.
- places_empty_synthetic.json: 정상적인 장소 검색 0건.
- 지오메트리와 거리의 값은 계약용 가상 데이터로 실제 이동 가능성을 보장하지 않는다.

공통 계약 검사: python shared/contracts/verify_contract.py
