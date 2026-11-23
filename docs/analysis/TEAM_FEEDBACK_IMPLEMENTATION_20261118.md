# 팀원 피드백 반영 및 Preview 배포 — 2026-11-18

## 결과

브랜치 `feature/ui-redesign-three-modes`, 기준 HEAD `da41711dae488768ab56597345478c8b42c73778`. 기존 미커밋 작업을 보존한 상태에서 구현했다. 사용자 승인에 따라 Preview 전용 기능 수정본을 배포했다. 공유 JSON 적재는 충돌 검사 후 사용자의 후속 지시에 따라 제외했다. 원격 push·안정 브랜치 변경은 하지 않았다.

| 항목 | 실제 반영 상태 | 범위·제한 |
|---|---|---|
| 발주 명세서 배송 상태 제거 | 완료·공개 검증 | `현재 배송 상태` 문구와 배지 제거. 기존 업무 승인·배송 처리와 상태 데이터는 보존 |
| HWP 식단 등록 | 완료·공개 미리보기 검증 | HWP5 표의 셀 좌표·제목 연도 사용. 실제 예시의 메뉴77개 추출. 확인 전 DB 저장하지 않음 |
| HWPX 식단 등록 | 완료·격리 저장 검증 | XML 표 셀 주소 사용. 합성 HWPX를 브라우저에서 미리보기→확인 저장. 실제 사용자 HWPX 예시는 아직 없음 |
| CSV 레시피 등록 | 완료·격리 저장 검증 | 기존 메뉴명/식재료명/사용량/단위 열과 호환. UTF-8/CP949 지원. 웹과 API 연결 |
| 구형 레시피 XLS | 변환 기능 완료·공개 다운로드 검증 | 두 시트의 메뉴·재료를 재료별432행 작성 양식으로 변환. 1인량·단위는 미기재 상태로 보존. 사용자가 실제 값을 채운 뒤 등록해야 함 |
| 조리지시서 새 예시 | 기존 구현 재사용·구조 비교 통과 | 실제8시트 중6개 업무 시트의 날짜/예상식수/메뉴/재료/총량/비고가 기존6열과 일치. 완전한 서식 복제를 주장하지 않음 |
| 공유 JSON | 제외 | PK 중복·외래키 누락. 실제 적재·기존 데이터 덮어쓰기 없음 |

## 사용 방법

- 식단 관리 → 파일 등록: HWP/HWPX 선택 → 식단 일괄 등록 → 날짜·끼니·메뉴 미리보기 → 교체 영향 동의 → 확인한 식단 저장.
- 레시피 파일 등록: CSV 또는 기존 Excel 선택 → 레시피 일괄 등록.
- 제공한 구형 XLS: 파일 선택 → **구형 레시피를 작성 양식으로 변환** → 내려받은 `recipe-fillable.xlsx`의 사용량·단위·재료 이름 검토 → 첫 시트를 업로드.
- 원본의 `우둔(30)` 같은 표현을 숫자/단위로 자동 해석하지 않는다. `무,들깨`처럼 나열된 재료는 별도 행으로 만들지만 수량은 임의 생성하지 않는다.
- 예시 문서 자체는 Preview의 생산 업무 데이터로 자동 적재하지 않았다.

## 코드와 안전성

- `meals/hangul_import.py`: HWP5/HWPX 파서. 16MB 제한, 압축 해제 크기 제한, 암호·배포용 HWP 거부, XML DTD/entity 거부, 셀 범위 제한. 날짜·끼니가 불분명하면 저장 대신 오류.
- `meals/views_extra.py`: 기존 업로더와 한글 파서 연결. 사용자 PK에 묶인 서명 미리보기, 10분 만료, 명시적 확인 필요. 기존 원자적 저장·사용 완료 식단 차단·연결 발주계획 무효화 재사용.
- `templates/meals/hangul_preview.html`: 메뉴 전체 확인 및 교체 영향 안내. 미리보기 진행 자체는 업무 데이터 생성 아님.
- `meals/upload_tables.py`: 공통 CSV/XLS 읽기 및 구형 양식 변환. 수량을 만들지 않으며 출력 문자열은 Excel 수식으로 실행되지 않도록 literal 처리.
- `meals/release_patch_views.py`, `meals/recipe_file_views.py`: 두 레시피 진입점의 CSV/XLS 지원. 기존 확정/사용 완료 메뉴 변경 보호 유지.
- `templates/meals/mealplan_bulk_upload.html`, `templates/meals/recipe_upload.html`: 업로드 확장자·버튼·안내 연결.
- `templates/procurement/order_detail.html`: 상태 배지 표시만 제거.
- `meals/management/commands/audit_shared_fixture.py`: 모델·PK·외래키 읽기 전용 진단. 적재 명령 아님.
- `requirements.txt`, `deploy/ui-preview/Dockerfile`: `olefile==0.47` 추가. 기존 패키지 일괄 변경·AI 모델 변경 없음.
- `.gitignore`, `.dockerignore`: 사용자 제공 `temp/`를 Git·이미지 입력에서 제외. 원본 파일은 보존.
- `integration_tests/test_reference_imports.py`: 신규14개. 기존 `test_colleague_feedback.py`의 명세서 테스트 보강.

신규 모델/migration 없음. 실제 DB 스키마 변경 없음. 한글 업로드의 확인 저장은 기존 같은 날짜·끼니 메뉴를 교체하고 식수 확정을 해제하므로 미리보기에서 영향 경고를 표시한다. 실제 사용 완료 식단이 하나라도 있으면 전체 변경을 롤백한다.

## 검증 결과

| 실행 | 결과 | 증거 |
|---|---|---|
| 전체 SQLite | 총443: 434통과·9skip·실패0 | `verification/feedback-deploy-20261118/sqlite.log` |
| 전체 MariaDB | 총443: 440통과·3skip·실패0 | `verification/feedback-deploy-20261118/mariadb.log` |
| Django check / makemigrations 검사 | 양쪽 성공·migration 변경 없음 | 같은 로그 |
| JavaScript | 16통과·실패0 | `verification/team-feedback-20261118/javascript.log` |
| 격리 Chromium | 5개 검증 지점 통과·pageerror0 | `verification/team-feedback-20261118/browser.json` |
| 공개 HTTPS Chromium | 12개 검증 지점 통과·pageerror0 | `verification/feedback-deploy-20261118/browser-public.json` |
| 백업 복원·시작 migration/seed | 기존 계정·권한·자격증명 보존 확인 | `restore-verification.json` |
| 배포 전후 데이터 | 세션/last_login 이외 업무 테이블 내용 동일 | `data-preservation.json` |
| 서비스·비밀값 보존 | 8000/8007/8010, Preview DB/cache 컨테이너 동일. 기존 비밀/env 파일 동일 | `service-protection.json`, `health.json` |
| 정리 | 작업용 DB/cache/브라우저 서버 및 두 네트워크 제거 | `cleanup.json` 및 작업 로그 |

신규14개는443개에 포함된다. DB별 중복 실행과 브라우저 체크포인트를 테스트 케이스에 더하지 않는다. SQLite9skip은 기존 경합/락 관련 등 해당 환경 비지원 검사이며 MariaDB3skip은 SQLite 전용 전시 데이터 성공 시나리오다.

공개 브라우저 첫 시도는 컨테이너 준비 완료 전에 로그인 필드를 기다리다 timeout됐다(`browser-before-ready.*`). 전체 서비스 healthy 이후 재실행한 최종12개가 통과했다. 격리 브라우저도 초기 내부 전용 네트워크에서는 호스트 포트 연결이 되지 않아 작업용 별도 브리지에 localhost 포트로 연결하여 재검증했다. 기능 실패를 무시한 것이 아니며 최종 로그와 초기 시도를 구분한다.

실제 HWP 예시·XLS 변환·조리지시서 비교 테스트3개는 로컬 `temp/` 예시가 없는 환경에서 skip된다. 이번 실행에서는 해당 파일이 있어 모두 실행했다. HWPX는 합성 문서 테스트이며 실제 현업 HWPX의 범용 호환성 또는 사용자 인수를 완료했다고 주장하지 않는다.

### 주요 실행 명령

```sh
docker build -f deploy/ui-preview/Dockerfile --target app -t snp-ui-preview-web:feedback-20261118 .
docker build -f deploy/ui-preview/Dockerfile --target proxy -t snp-ui-preview-proxy:feedback-20261118 .
npm --prefix frontend test
```

격리 MariaDB/Redis 네트워크와 비공개 테스트 env를 준비한 후, 아래 명령을 두 settings로 각각 실행했다. 이 테스트 자원은 현재 정리되었으므로 재실행 시 새 격리 자원이 필요하다.

```sh
for settings in config.test_settings config.auth_mysql_test_settings; do
  docker run --rm --user "$(id -u):$(id -g)" \
    --network snp-feedback-release-20261118 --read-only --tmpfs /tmp \
    --env-file .ui-preview/audit/feedback-deploy-20261118/test.env \
    -e DJANGO_SETTINGS_MODULE="$settings" -e PYTHONPATH=/workspace \
    -e PYTHONDONTWRITEBYTECODE=1 -e ACCOUNT_RECOVERY_REDIS_URL=redis://auth-cache:6379/15 \
    -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 \
    -v "$PWD:/workspace:ro" -w /workspace --entrypoint sh \
    snp-ui-preview-web:feedback-20261118 -ec \
    'python -B manage.py check; python -B manage.py makemigrations --check --dry-run; python -B manage.py test --verbosity=2'
done
```

Preview 전용 배포:

```sh
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml config --quiet
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 240 web recovery-mail proxy
```

배포 이미지: `snp-ui-preview-web:feedback-20261118`, `snp-ui-preview-proxy:feedback-20261118`와 기존 `three-modes` 별칭 동기화. 롤백 이미지 `*:pre-feedback-20261118`와 권한600 DB 백업을 `.ui-preview/`에 보존했다. 복원 검증에 사용한 DB만 정리했으며 Preview DB·볼륨을 교체하지 않았다. 현재 Preview5개 서비스 모두 healthy. 주소 `https://ui.jinnuu.site`, 호스트 포트8011.

## JSON이 충돌하는 이유: 실제 스키마

```text
meals.Menu(PK) ← Recipe.menu(FK)
inventory.Ingredient(PK) ← Recipe.ingredient(FK)
DietPlan(PK) ← DietMenu.diet_plan(FK) → Menu(PK)
accounts.User(PK) ← procurement.Supplier.user(OneToOne)
accounts.User(PK) ← PurchaseOrder.supplier(FK)
PurchaseOrder(PK) ← OrderItem.purchase_order(FK)
inventory.Ingredient(PK) ← OrderItem.ingredient(FK)
accounts.User(PK) ← ProcurementPlan.created_by(FK)
inventory.Ingredient(PK) ← ProcurementPlanLine.ingredient(FK)
accounts.User(PK) ← ProcurementPlanLine.supplier(FK)
```

근거: `meals/models.py`의 Recipe·DietMenu 및 `procurement/models.py`의 Supplier·PurchaseOrder·OrderItem·ProcurementPlanLine. 특히 발주의 `supplier`는 **업체 테이블의 PK가 아니라 사용자 PK**다. 업체 레코드만 추가해도 업체 계정 참조가 해결되지 않는다.

Django fixture는 CSV처럼 이름을 보고 새로운 번호를 만들어 넣는 방식이 아니다. `model`과 `pk`로 레코드를 찾으며 같은 PK가 있으면 기존 행을 갱신할 수 있다. 서로 다른 DB가 독립적으로 번호를 발급했으므로 같은 숫자가 같은 품목/메뉴라는 보장이 없다.

아래는 원리 설명용 가상 예시이며 실제 PK/품목 대응을 주장하지 않는다.

```json
{"model":"meals.recipe","pk":101,"fields":{"menu":12,"ingredient":34,"required_amount":"0.05","unit":"kg"}}
```

- Preview의 Recipe101이 이미 다른 레시피라면 위 데이터는 신규 등록이 아니라 기존101을 바꾸려 한다.
- 원본의 Ingredient34가 감자이고 Preview의34가 당근이라면 외래키 제약은 통과해도 잘못된 재료로 계산된다.
- Preview에 Ingredient34 자체가 없고 fixture에도 없다면 참조 무결성 오류가 발생한다.
- 따라서 레시피 PK만 새로 매기거나 이름만 맞추는 것으로 충분하지 않다. 메뉴·재료·업체·사용자·발주 등 모든 참조를 함께 재매핑해야 한다.

### 실제 사전 검사 수치

총7,887레코드. 현재 Preview와 **PK 번호가 겹치는 레코드519건**. 겹친 번호가 실제 동일 업무 객체인지는 이번 검사만으로 확정하지 않았다.

| 모델 | PK 중복 수 |
|---|---:|
| Menu | 33 |
| Recipe | 36 |
| DietPlan | 67 |
| DietMenu | 211 |
| Supplier | 2 |
| PurchaseOrder | 17 |
| OrderItem | 62 |
| ProcurementPlan | 2 |
| ProcurementPlanLine | 77 |
| AttendancePrediction | 12 |

대상 DB에도 없고 fixture 내부에도 없는 외래키 참조 **6,016회**를 확인했다. 이는 고유 PK 개수가 아니라 각 행의 누락 참조 횟수다.

| 연결 | 누락 참조 횟수 |
|---|---:|
| Recipe → Ingredient | 3,504 |
| Supplier → User | 7 |
| PurchaseOrder → User(공급업체 계정) | 203 |
| OrderItem → Ingredient | 1,876 |
| ProcurementPlan → User(작성자) | 2 |
| ProcurementPlanLine → Ingredient | 212 |
| ProcurementPlanLine → User(공급업체 계정) | 212 |

실제 Preview에 대해 DB 세션을 READ ONLY로 설정하고 진단했다. 원본 JSON에는 `inventory.ingredient`와 `accounts.user` 레코드가 없다. 사용자 지시에 따라 적재 대상에서 제외했다. 나중에 통합하려면 사용자 비밀번호·개인정보를 공유하는 대신 익명화된 계정/업체 매핑과 식재료 마스터를 준비하고, 격리 DB에서 PK 재매핑·수량 단위·중복을 검증해야 한다. `loaddata`를 기존 Preview에 바로 실행하지 않는다.

## 남은 사항

1. 사용자 실제 HWPX 예시 확보 후 추가 호환성 검증.
2. 구형 XLS의 누락된 1인량·단위를 영양사가 직접 확인·입력. 이 예시는 불완전하므로 자동 레시피 등록 완료로 표시하지 않는다.
3. 조리지시서 예시는 입고분 날짜 제목이며 현재 시스템은 조리일·끼니 기준이다. 열폭도 원본 시트마다 다르다. 주요6열은 보존하되 업무 기준과 공백 시트를 무조건 복제하지 않았다.
4. 임의의 모든 HWP/HWPX 형식 지원은 아님. 날짜 가로 배치·끼니 세로 배치의 표와 명시적 연도가 필요하며 인식 불가 문서는 명확히 거부한다.
5. 실제 영양사 사용자 인수·현장 업무 완료 판정은 미실시.

## 스크린샷

- 격리 HWP 미리보기: `verification/team-feedback-20261118/screenshots/01-hwp-preview.png`
- 격리 CSV 저장 화면: `verification/team-feedback-20261118/screenshots/02-recipe-csv.png`
- 모바일 업로드: `verification/team-feedback-20261118/screenshots/03-mobile-upload.png`
- 실제 공개 HWP 미리보기: `verification/feedback-deploy-20261118/screenshots/09-hwp-preview.png`
- 기존8개 주요 업무 화면도 같은 공개 증거 폴더에 재확보했다.
