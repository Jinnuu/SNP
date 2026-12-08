# 관리자 명의 공유 fixture — 2026-11-18

## 사용자 지시와 적용 범위

누락된 원본 사용자 계정을 복제하지 않고 기존 `NUTRITION_ADMIN_USERNAME` / `SUPPLIER_ADMIN_USERNAME` 기준으로 연결한다. 사용자 지적을 반영해 원본 사용자 fixture 추가 요청을 중단했다. 이번에는 로컬 변환 기능·최소 migration·격리 적재 검증까지 수행했다. Preview DB에는 읽기 전용 계정/충돌 조회만 실행했다. 기존 계정, 비밀번호, 업무 데이터, 운영 서비스 변경 및 배포는 없다.

## 구현

- `meals/shared_fixture.py`: UTF-16/UTF-8 입력, 허용 모델 검사, 중복 입력 PK 거부, 모델별 새 PK 배정, 내부 FK 재매핑, 원본 사용자→관리자 매핑, 누락 FK 거부, 기존 날짜·끼니/발주계획 request_key 충돌 탐지.
- `meals/management/commands/prepare_shared_fixture.py`: 변환 파일과 원본 PK/사용자 참조 대응 보고서 생성. DB 쓰기 없음. 출력 권한0600, 기존 출력 덮어쓰기 금지. 충돌 시 적재 파일 생성 중단.
- `meals/models.py`, migration `0007_menu_nullable_cooking_notes.py`: Menu.cooking_notes만 NULL 허용. 기존 데이터 삭제 없음. 다른 수량/필수 FK 제약은 유지.
- `meals/cooking.py`, `templates/workflow/recipes.html`: NULL 조리 정보가 문자열 None으로 출력되지 않도록 빈 표시.
- 원본 Recipe.unit=NULL은 필수 수량을 바꾸지 않고 입력 허용 빈 문자열로 변환한다. 단위나 기준량을 추정하지 않는다.
- `integration_tests/test_shared_fixture.py`: 8개 회귀 테스트.

## 관리자 연결과 업체 이력

작성자 FK(created_by)는 NUTRITION_ADMIN_USERNAME, 식재료/발주의 supplier FK는 SUPPLIER_ADMIN_USERNAME으로 연결한다. 사용자/그룹/승인 상태는 가져오거나 변경하지 않는다. 원본 업체7개를 한 User에 모두 연결하면 Supplier.user의 OneToOne 제약과 충돌한다. 따라서 원본 업체 프로필7개는 user=NULL인 과거 업체 정보로 보존하고 원래 사용자 참조 및 새 PK 대응을 변환 보고서에 남긴다. 주문상의 거래처는 지정 공급업체 관리자로 통합된다. 즉 과거 주문의 원래 업체 구분은 대응 보고서로 추적하며, 기존 주문 화면이 원본 업체7개를 각각 거래처로 표시하는 구조는 아니다. 이 차이를 숨기지 않는다.

**로그인만으로 모든 업체/조직 데이터를 공개하도록 권한을 풀지는 않았다.** 식단·메뉴는 작성자 개인 필터가 아닌 기존 승인된 영양사 조직 권한을 따르고, 발주는 SUPPLIER_ADMIN_USERNAME의 업체에 승인 연결된 계정에서 조회한다. 미승인/정지 사용자와 다른 조직에는 기존 차단을 유지한다. ‘모든 로그인 사용자’에게 서로 다른 업체의 비공개 발주까지 전부 공개하는 정책은 적용하지 않았다.

## 실제 Preview 읽기 전용 결과

admin, NUTRITION_ADMIN_USERNAME, SUPPLIER_ADMIN_USERNAME 모두 ACTIVE/활성. 두 업무 관리자의 기존 조직 연결을 유지했다. 원본 9,068건 중 기존 날짜·끼니와 겹치는 식단16건을 탐지했다. 기존 식단을 덮어쓰거나 unique_diet_plan 제약을 없애지 않았다. 기존/새 메뉴가 섞이는 것도 막는다. 사용자에게 기존 식단 유지·공유 중복 제외 또는 비교 후 건별 선택을 질문했다.

## 실행 증거

- 격리 SQLite 전체 입력: 9,068건 PASS.
- 격리 MariaDB 전체 입력: 9,068건 PASS.
- 신규8개+기존 조리지시서16개 = 24개 관련 회귀. 최종 로그는 아래 경로에 보관.
- Django check 성공, makemigrations --check --dry-run 변경 없음.
- 전체 프로젝트 회귀/공개 브라우저/Preview 적재·migration·재배포: 미실행.

증거: `verification/shared-fixture-admin-20261118/`의 `sqlite-final.log`, `mariadb-final.log`, `real-files-load.json`, `real-files-mariadb.json`, `preview-readonly.json`. 초기22개 검증 이후 NULL 단위/원본 보존2개를 추가해24개로 재실행했다. 초기 컨테이너UID 권한/합성 공급업체 상태 오류는 테스트 준비 문제로 수정했으며 실제 계정 상태는 바꾸지 않았다.

테스트 컨테이너는 읽기 전용 소스, 임시 /tmp를 사용했다. MariaDB는 작업 전용 네트워크와 tmpfs 데이터 디렉터리로 구성했다. 기존 DB/볼륨과 공유하지 않았다.

## 후속 작업 / 제한

1. 기존 식단16건의 처리 확정. 기본 안전 방향은 기존 데이터 보존이며 실제 변경은 아직 없음.
2. 변환 출력은 해당 시점의 PK 최대값을 기준으로 만든 **준비 파일**이다. 동시 쓰기가 있는 Preview에 그대로 loaddata하지 않는다. 실제 적용에는 백업·잠금·재검사·원자적 적재·적재지문 중복 방지 절차가 별도로 필요하다.
3. 기존 Preview 백업 복제 DB에서 병합 전후 업무 데이터와 조직 접근까지 검증 후 Preview migration/적재 수행.
4. 원본 미기재 규격·레시피 단위는 빈 값이며, 계산에 필요한 명시적 규격을 임의 생성하지 않는다.
5. 현재 입력에는 재고 입출고·검수 기록이 없다. 발주 완료 상태가 실제 입고재고를 증명하지 않는다. 기존 재고를 자동 증감하지 않는다.
6. 실제 Preview 배포/데이터 적재는 이번에 실행하지 않았다. 원격 push 및 커밋 없음.
