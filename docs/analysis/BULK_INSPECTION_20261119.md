# 발주별 일괄 검수 — 2026-11-19

## 사용자 흐름

납품·검수 목록의 ‘검수 기록·확인 (일괄)’ → 해당 발주 미검수 품목 표시 → 품목 체크 또는 전체 선택 → 실제 납품량·합격량·상태·규격·유통기한·비고 확인/수정 → ‘선택 품목 검수·입고 확정’.

기존 개별 검수 및 회차별 납품·검수 링크는 유지한다. 수량 기본값은 발주 예정량이며 실제 물품 확인을 대신하지 않는다. 체크만으로 입고되지 않고 확정 버튼과 확인 대화상자를 거친다.

## 범위와 데이터 보호

- 발주별 최대100개 선택. 남은 미검수 품목은 다음 처리에서 표시한다.
- 선택하지 않은 품목은 저장하지 않는다.
- 기존 검수 완료 및 납품 회차가 있는 품목은 일괄 신규 화면에서 제외한다. 기존 분할 납품은 회차별 화면 사용.
- 합격량만 기존 inspect_item/register_lot 경로로 입고한다.
- 모든 선택 품목을 하나의 트랜잭션으로 처리한다. 마지막 품목 오류도 앞선 검수/입고/lot를 롤백한다.
- 발주·품목·식재료 잠금, 같은 내용 재전송 시 기존 검수 반환, 다른 내용으로 기존 검수를 덮어쓰기 금지.
- 다른 발주 품목 ID, 중복 선택, 과다 선택, 합격량 초과, 미기록 사유, 지난 유통기한 등은 기존 규칙과 함께 차단.
- 서버 RBAC와 서비스 inspection.write 검사, CSRF 적용. 공급업체/조회 전용/익명 쓰기 차단.
- 자동화 쓰기 검증은 격리 DB에서만 수행한다. 공개 사이트의 실제 물품은 일괄 확정하지 않는다.

## 변경 파일

- procurement/workflow.py: inspect_items 원자적 일괄 서비스, 기존 inspect_item 재사용.
- procurement/workflow_views.py: bulk_inspection GET/POST, 선택 행별 기존 InspectionForm 재사용.
- procurement/urls.py: workflow/inspections/bulk/<발주ID>/ 연결.
- accounts/rbac.py: 읽기/쓰기 권한 명시.
- templates/workflow/inspections.html: 일괄/개별/회차별 진입점.
- templates/workflow/bulk_inspection.html: 전체 선택, 행별 수량/규격/상태 입력, 선택 수, 저장 확인, 오류 보존.
- integration_tests/test_bulk_inspection.py: 신규9개 회귀.
- 신규 migration 없음. 기존 검수/재고 자료 변환·삭제 없음.

## 실제 검증

- Django check 통과.
- makemigrations --check --dry-run 변경 없음.
- SQLite 전체527개:517 pass,10 skip,실패·오류0.
- MariaDB 전체527개:524 pass,3 skip,실패·오류0.
- 신규9개: 재시도 중복 입고 방지, 전체 롤백, 부분 합격, 타 발주/중복 선택 차단, GET 무변경 및 선택 행만 저장, 권한, 입력 오류 보존, 빈/잘못된 선택, CSRF.
- 기존 MariaDB 병행 검수/재고 경합 테스트도 전체 회귀에 포함. 신규 다품목의 별도 동시 브라우저 경합은 수행하지 않았다.
- 격리 Chromium5지점: 로그인→두 품목 전체 선택 및 합격량2/3kg 수정→일괄 저장→동일 POST 재전송→완료 품목 재선택 제외.
- 격리 DB 재조회: 검수2건, 입고2건, 합격 합계5kg, lot잔량5kg. 재전송 후 추가 입고0.
- JavaScript 단위 스위트는 이번에 별도 재실행하지 않았다. 신규 체크박스 동작은 실제 Chromium에서 검증했다.

증거: verification/bulk-inspection-deploy-20261119/의 sqlite-full.log, mariadb-full.log, browser.json, browser-db-proof.json, screenshots/selected.png, 복원/배포 기록.

## 적용

Preview 전용 백업·격리 복원 및 원본 테이블 fingerprint 일치 확인 후 web/recovery-mail/proxy만 적용한다. 기존 운영 서비스/DB/cache/비밀 파일은 보존한다. 공개 검증은 링크와 화면 GET만 확인한다. 적용 후 결과는 아래에 추가한다.

## 적용 완료

Preview web/recovery-mail/proxy 반영,5개 컨테이너 healthy 확인. 공개 Chromium에서는 기존 영양사 로그인→목록의 일괄 검수 링크→실제 미검수4개 전체 선택→1개 선택 해제/개수 갱신을 확인했다. 실제 검수 확정 POST는 하지 않았다. public.json/public.log 및 screenshots/public-bulk.png 참조.

기존 8000/8007/8010과 Preview DB/cache의 ID·이미지·시작 시각·마운트·포트 및 기존 비밀 파일 동일 여부를 확인했다(preservation.json). 검증에 사용한 별도 DB·Redis·브라우저 컨테이너/네트워크는 소유 라벨 확인 후 정리했다. 비공개 백업과 롤백 이미지는 유지했다. 기존 미커밋 작업을 보존했으며 안정 브랜치 변경이나 원격 push는 하지 않았다.

## 2026-11-20 사용자 의도에 맞춘 목록 직접 처리

이전 배포는 ‘발주별 상세 일괄 입력’이었다. 사용자가 원한 ‘목록에서 체크→일괄 검수 버튼→처리’와 달라 다음을 추가했다.

- 납품·검수 목록 각 미검수 품목에 체크박스와 상단 ‘일괄 검수’ 버튼.
- 선택한 품목을 발주 수량 전량 납품·정상 합격으로 바로 기록. 확인 대화상자에 이 의미를 표시한다.
- 여러 발주에서 선택 가능, 최대100개. 전량 납품/정상 확인 메모를 품목별 기록에 저장한다.
- 실제 수량 차이/일부 불합격은 기존 상세 일괄 입력·개별 검수를 사용한다. 부분 입고를 전량 입고로 자동 바꾸는 기능이 아니다.
- 공통 유통기한은 해당하는 경우 입력. 규격 미등록, 이미 검수, 분할 납품 회차, 재검토/완료 발주는 직접 선택 대상에서 제외한다.
- 목록의 GET 필터는 성공/실패 후 유지한다.
- service inspect_selected_items는 발주를 ID순 잠근 뒤 선택 품목을 다시 읽고 처리한다. 전체 선택을 하나의 트랜잭션으로 묶어 뒤쪽 발주 오류도 전부 롤백한다.
- 기존 inspect_items/inspect_item을 재사용해 입고·lot·재시도 규칙을 유지했다. schema/migration 변경 없음.

수정: procurement/workflow.py, procurement/workflow_views.py, templates/workflow/inspections.html, integration_tests/test_bulk_inspection.py.

실행 결과: SQLite532개(522 pass/10 skip), MariaDB532개(529 pass/3 skip), 실패·오류0. 신규 직접 처리5개 테스트 포함. Django check 통과, makemigrations 변경 없음.
격리 Chromium4지점: 검수 목록2품목 전체 선택→일괄 버튼/확인만으로 처리→완료 체크 제외→동일 POST 재시도. DB 검증:2품목·입고2건·합격 총6kg, 재시도 추가 입고0.
증거: verification/quick-inspection-deploy-20261120/ (sqlite-full.log, mariadb-full.log, browser.json, browser-db-proof.json, screenshots/).

공개 Preview 적용 전 백업/격리 복원을 검증했다. 공개 사이트에서는 버튼/체크 동작만 확인하고 실제 검수 확정은 하지 않는다. 과거 상세 입력 기능도 계속 유지한다.

11월20일 공개 배포 완료: Preview5개 healthy. 실제 검수 목록에서 체크 가능한54개 품목과 ‘일괄 검수’ 버튼, 전체 선택54개/해제를 확인했다(public.json). 공개 검수 저장은 실행하지 않았다. 기존 컨테이너/DB/cache/비밀 파일 보존 확인, 소유 라벨을 확인한 격리 자원과 테스트 비밀 파일만 정리했다(preservation.json,cleanup.json).
