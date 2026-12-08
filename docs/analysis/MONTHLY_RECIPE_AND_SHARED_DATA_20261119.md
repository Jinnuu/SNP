# 식단 UI 통합·수량 없는 레시피 등록·공유 데이터 준비 — 2026-11-19

## 범위와 실제 반영 상태

브랜치 `feature/ui-redesign-three-modes`, HEAD `da41711`. 작업 시작 시 미커밋/미추적125항목이 있어 보존한 채 확장했다. 현재 변경은 로컬 소스와 격리 검증 환경에만 반영했다. Preview 배포·실제 DB migration/적재·push·안정 브랜치 변경은 실행하지 않았다.

| 요청 | 실제 결과 |
|---|---|
| 2. 브랜치 통합 | 현재 HEAD는 기존 sprint-final 및 integration/sprint-final-kanghoon2-20261104 이력을 포함한다(git merge-base --is-ancestor 성공). **새 대상 브랜치명이 없어 추가 병합은 보류**. 사용자에게 정확한 이름 요청 |
| 3. 강훈 데이터 | 기존 관리자 매핑/PK·FK 변환에 기존 식단 보존 옵션과 JSON meal_ids 재매핑 추가. 실제 Preview 읽기 전용 검사에서 준비 가능. **실제 DB 적재/복제DB 전체 병합 미실행** |
| 4. 일간·주간·월간 UI 통합 | 세 진입점 모두 기존 월간 달력 및 동일 편집 모달 사용. 일간 날짜 선택 시 모달 자동 표시, 주간 선택 범위 강조/이전·다음 주/다음 월요일 편집 유지. 기존 POST·AJAX URL 및 확정/사용 완료 보호 유지 |
| 5. 수량 없는 레시피 | 웹 업로드/API에서 등록 허용. 총량/정수 식수 명시 시 나눠 계산. 근거 없으면 NULL(기준량 미입력). 기존 정상 수량 빈칸 덮어쓰기 방지. 구형 XLS 중복 빈 열 제목 오류도 수정 |

## 수량 처리 규칙

- 명시한 1인분 수량은 기존 양수·유한값·소수점6자리 검증 유지. 음수/0/NaN/문자열을 누락으로 위장하지 않는다.
- 1인분 미기재 + 총량5kg + 예상 식수100명 + 단위kg → 0.050000kg. 소수점6자리 HALF_UP, 반올림 결과0은 등록 오류로 처리.
- 계산 근거 없으면 미입력으로 저장하며 0이나 임의 표준 레시피 양을 만들지 않는다.
- 기존 레시피 수량이 있으면 빈 업로드가 이를 지우지 않으며 기존 단위도 유지한다.
- 여러 재료가 한 칸에 있고 기준량이 없는 구형 양식은 재료별 분리. 여러 재료의 합계 총량을 각각의 재료에 중복 할당하지 않는다.
- 새 수량이 미입력인 레시피는 조리지시서에서 계산 불가 경고, 재고 차감에서 경고/차단, 식단 발주에서 보완 안내. 관련 보고서가 미입력값을0으로 출력하지 않도록 수정.
- 부족 수량 보완은 기존 메뉴/레시피 수정 화면 사용. 불명확한 단위/납품 규격은 자동 추정하지 않는다.
- 현재 웹 업로드/API는 기본 첫 시트 처리 흐름을 유지한다. 여러 시트 전체를 자동 병합하는 일반 기능을 완료했다고 주장하지 않는다.

## 변경 파일(이번 작업 기준)

- `meals/recipe_amounts.py`: 명시적 근거에 따른 수량 계산과 기존 값 보호 공통 함수.
- `meals/models.py`, `meals/migrations/0008_recipe_nullable_required_amount.py`: Recipe.required_amount NULL 허용. 데이터 삭제/재작성 없음. NULL이 남으면 역적용 거부.
- `meals/recipe_file_views.py`, `meals/release_patch_views.py`: API/화면 업로드, 총량·식수 헤더, 누락 컬럼 허용, 처리 상태, XLS 빈 헤더 고유화 및 재료 분리.
- `templates/meals/recipe_upload.html`, `templates/meals/menu_list.html`, `templates/workflow/recipes.html`: 미입력/기존값 유지/자동 계산 상태와 후속 보완 안내.
- `meals/views.py`, `meals/views_extra.py`, `templates/meals/mealplan_list.html`: 공통 월간 달력 진입점 및 일간/주간 편집 연결. 보고서 미입력 표시.
- `meals/views_new_docs.py`, `procurement/views.py`: 미입력 수량을0으로 간주하지 않는 보고서/발주 안내.
- `meals/shared_fixture.py`, `meals/management/commands/prepare_shared_fixture.py`, `integration_tests/test_shared_fixture.py`: 기존 식단 보존 변환 옵션과 JSON 참조 보호.
- `integration_tests/test_recipe_optional_amount.py`: 신규9개. 실제 XLS 조건부 검사 포함.

위 파일 중 일부에는 기존 미커밋 변경이 이미 있었으므로 이번 목록은 전체 git diff를 이번에 새로 작성했다는 뜻이 아니다. 원본 `~/sprint7`은 변경하지 않았다.

## 강훈 데이터: 기존 데이터 보존

`prepare_shared_fixture ... --nutrition-admin NUTRITION_ADMIN_USERNAME --supplier-admin SUPPLIER_ADMIN_USERNAME --keep-existing-meals --output <새 파일>` 옵션을 추가했다. 이 명령은 준비 파일 생성용이며 DB에 쓰지 않는다.

Preview 읽기 전용 대조:

- 원본9,068건 → 준비8,955건.
- 기존 날짜·끼니 식단16건 보존, 해당 원본 식단메뉴82건과 MealForecast15건 제외.
- 기존 식단에 원본 메뉴/최종 식수를 섞거나 덮어쓰지 않는다.
- 발주계획 JSON meal_ids도 새/보존 식단 ID로 변환한다. FK 필드뿐 아니라 이 JSON 참조가 필요함을 확인했다.
- 원본 발주203건/계획2건은 needs_review=True로 준비한다. 원본 스냅샷의 source_fingerprint/details는 역사 기록이며, 대상 DB의 현재 발주 승인 근거로 사용하지 않는다.
- 원본 공급업체7개 프로필 및 관리자 명의 처리의 한계는 기존 관리자 매핑 보고서와 동일하다.
- 준비 파일은 생성 시점 최대 PK를 쓰므로 동시 쓰기가 있는 실제 Preview에 그대로 loaddata하지 않는다. 복제 DB 전후 비교, 원자적 적재 및 재실행 지문 보호를 구현/검증한 뒤 실제 반영해야 한다. **8,955건이 실제로 적재된 것은 아니다.**

## 검증

실행 증거는 `verification/monthly-recipe-20261119/`에 보관한다.

- 신규 업로드/UI9개: PASS (`new-tests-final.log`).
- Django check / makemigrations --check --dry-run: 성공, 누락 migration 없음.
- 최종 전체 회귀: `sqlite-release.log`, `mariadb-release.log` 참고. 최종 집계는 아래에 기록.
- JavaScript16개 PASS (`javascript.log`).
- Chromium 격리 MariaDB: 로그인, 월/주/일 공통 달력, 메뉴 추가→재조회, 빈 수량 CSV 등록, 총량5/100 자동 계산, 모바일390px 페이지 넘침 없음 등8개 검증 지점 PASS, pageerror0 (`browser.json`). 실제 사용자 인수 완료를 뜻하지 않는다.
- 스크린샷: `month-desktop.png`, `week-desktop.png`, `day-desktop.png`, `recipe-desktop.png`, `month-mobile.png`.
- 기존 서비스는 재시작하지 않았다. Preview5개 healthy, 기존 my-capstone/my-capstone-sprint7 실행 유지. 실제 서비스 쓰기 검증 없음.

초기 전체489개 실행에서 구형 XLS의 중복 빈 헤더에 따른 실제 실패1개가 나왔다. 빈 열에 고유 이름을 부여한 뒤 재검증했다. 별도로 초기 신규 테스트의 결과 tuple 참조 오류를 바로잡았다. 브라우저 재시작 직후 연결 reset은 격리 서버 준비 전 실행이 원인이었으며 HTTP200 확인 후 최종 재실행했다. 초기 실패 로그를 보존한다. AI 테스트의 의도적 모델 미가용 예외 로그와 경고는 원래 회귀 시나리오이며 AI 코드는 수정하지 않았다.

주요 실행 형태:

```sh
# 작업용 MariaDB/Redis만 연결한 새 네트워크; 소스 읽기 전용
# 동일 명령을 config.test_settings / config.auth_mysql_test_settings로 각각 실행
python -B manage.py check --settings=config.test_settings
python -B manage.py makemigrations --check --dry-run --settings=config.test_settings
python -B manage.py test --settings=config.test_settings --verbosity=1
npm --prefix frontend test
```

컨테이너 명령은 --read-only, --tmpfs /tmp, 작업 전용 env 및 네트워크를 사용했다. SQLite/MariaDB의 계정 복구 Redis DB도 최종 실행에서는15/14로 분리했다. 브라우저는 별도 snp_monthly_browser 스키마/Redis13, localhost18119 포트만 사용했다. 실제 사용자 비밀번호는 조회·변경하지 않았고 테스트 자격증명을 보고서에 남기지 않았다.

## 남은 작업

1. 추가 병합할 정확한 원격 브랜치 확인.
2. 공유 데이터의 현재 Preview 복제 DB 병합 리허설, 중복 실행/동시 적재 방지, 업체 이력 표시 방법 확인.
3. 필요한 경우 Preview 백업/복구 검증 후 이번 migration과 UI/업로드 수정 배포. 이번에는 배포하지 않았다.
4. 실제 현업 XLS/XLSX 다른 양식과 다중 시트 지원 범위 추가 확인.

## 최종 집계

| 검증 | 전체 | 통과 | 건너뜀 | 실패 |
|---|---:|---:|---:|---:|
| SQLite |490|480|10|0|
| MariaDB |490|487|3|0|
| JavaScript |16|16|0|0|

브라우저는 별도8개 체크포인트이며 Django490개와 합산하지 않는다. 최종490개에는 이번 신규 업로드/UI9개와 공유 데이터 보호 신규1개가 포함된다. 초기489개 실행과 최종490개를 중복 합산하지 않는다. MariaDB의 migration 이력 사전 점검에서 빈 작업 DB 이름에 대한 경고가 있었으며 실제 테스트 DB 생성 및 migration 적용, 전체 테스트는 통과했다. SQLite skip10개는 해당 DB 비지원 경합/락 등 기존 검사이며 MariaDB skip3개는 SQLite 전용 전시 데이터 검사다.

검증 후 작업 전용 브라우저·Redis·MariaDB 컨테이너와 네트워크를 제거했다. 원래 Preview/운영 자원은 정리 대상에 포함하지 않았다. Git HEAD는 da41711로 유지했고 이번 변경은 미커밋 상태다.
