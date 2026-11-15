# 공공기관 3형 확정 및 Preview 적용

2026-11-11 KST. 사용자 요청에 따라 UI Preview에 실제 배포했다. 브랜치 `feature/ui-redesign-three-modes`, 기준 HEAD `aa25665`, 기존 미커밋 작업 보존. `sprint-final` 변경·병합·원격 push 없음.

## 결과

- 접속: https://ui.jinnuu.site / http://127.0.0.1:8011
- 기존 공공기관 3형(Civic) 고정. 과거 브라우저의 Green 선택값도 Civic으로 정규화. 모드 전환 UI 없음. 비활성 모드 보존본 유지.
- 화면 헤더·브라우저 제목·로그인/가입·문서·복구 메일의 `식수센스` 표기를 `SNP`로 정리. 헤더는 `SNP / 급식 운영 관리`로 표시.
- `<img src=x onerror="window.__qaXss=1">`는 템플릿 오류가 아니라 실제 Preview의 `meals.Menu` PK4에 있던 과거 XSS 검증 메뉴명이었다. 기존 HTML 이스케이프를 해제하지 않았으며 보안 검증 코드/테스트도 제거하지 않았다.
- PK4의 이름만 `시연 메뉴`로 변경. 메뉴/레시피/식단 연결이나 행을 삭제하지 않았다. `preview.qa_menu_renamed` 감사 기록에 전후 상태와 요청 배경을 기록했다. 원래 테스트 문구는 감사 이력과 비공개 백업에서 보존된다.

## 백업·복원·데이터 보호

1. 기존 Preview 이미지를 `snp-ui-preview-{web,proxy}:pre-civic-20261111`로 보존했다.
2. Preview SQL 백업을 `.ui-preview/backups/` 아래0600 비공개 파일로 생성했다. DB/SMTP/Django/시범 계정 비밀 파일과 `compose.env`는 변경하지 않았다.
3. 새 tmpfs MariaDB에 백업을 복원해 원래 모든 테이블의 행 수·fingerprint 일치를 확인했다. 이 환경에서 신규 migration과 seed를 실행해 계정·비밀번호·권한·기존 예측 보존을 검증했다.
4. 첫 적용 직전 재검사에서 식단/식단메뉴 행 수가 각각4→2로 바뀐 것을 감지해 배포를 중단했다. 본 작업의 실제 데이터 쓰기를 실행하기 전의 변화이며 변경 주체는 조사하지 않았다. 최신 데이터를 다시 백업·별도 스키마에 복원·검증한 후 적용했다. 변경된 식단을 옛 백업으로 되돌리지 않았다.
5. 실제 배포 후 원래 테이블/컬럼의 데이터 fingerprint를 비교했다. 예상한 PK4 이름 변경, 새 migration·모델 permission/content-type·감사 행, 시범 계정 로그인 시각/세션을 구분한 뒤 원래 업무 데이터와 계정 속성이 동일함을 확인했다.
6. 원래8000/8007/8010 컨테이너 및 Preview DB/cache의 ID·이미지·시작시각·마운트·포트와 실행 상태가 유지됐다. 다른 프로젝트/터널/볼륨을 변경하지 않았다.

실제 적용된 추가형 migration은 `forecasting.0003_attendanceprediction_revision_and_more` 및 기존 로컬 분할 납품 구현의 `procurement.0013_repeated_deliveries`다. 후보 이미지와 기존 코드의 스키마 의존성을 맞추기 위해 함께 적용했다. 기존 데이터 변환·삭제나 재고/발주 생성은 하지 않았다. 새 납품 이력 테이블 추가 자체는 실제 분납 업무를 수행한 것을 의미하지 않는다.

## Docker

새 이미지:

- `snp-ui-preview-web:civic-20261111`
- `snp-ui-preview-proxy:civic-20261111`

기존 Compose 기본 태그 `three-modes`도 위 검증된 이미지로 맞춰 다음 재시작에서 이전 UI로 돌아가지 않게 했다. 기존 프로젝트/DB/네트워크/볼륨을 그대로 사용하고 웹·메일 작업·프록시만 교체했다.

```sh
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env \
  -f compose.ui-preview.yml config --quiet
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env \
  -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 240 web recovery-mail proxy
```

현재5개 서비스 모두 healthy. 실패 복구 시 기존 이미지 태그로 웹/프록시/메일 컨테이너만 되돌리고 추가된 스키마와 이력은 보존하는 계획을 확보했다. 실제 DB를 이전 덤프로 덮어쓰는 복구나 이력을 삭제하는 역migration은 수행하지 않았다.

## 검증

증거: `verification/civic-final-20261111/`.

| 항목 | 결과 |
|---|---|
| SQLite 관련 회귀 | 53개 중51 통과·2 건너뜀·실패0 (`sqlite-targeted.log`) |
| MariaDB 전체 회귀 | **391개 통과·실패0** (`mariadb-full.log`) |
| Django check / migration drift | 통과, 예상 외 새 migration 없음 |
| 프론트엔드 | TypeScript/Vite 빌드 성공 (`frontend-build.log`) |
| 백업 복원 및 신규 스키마/seed | 통과 (`restore-verification.json`) |
| 공개 HTTPS Chromium | **8개 검증 지점 통과**, pageerror0 (`browser-public.json`) |
| 공개 기능 | 기존 합성 영양사 계정 로그인·로그아웃, Civic 고정, 메뉴·월간 식단·예측·재고 읽기, 모바일390×844 |
| 로컬 접속 | `Host: ui.jinnuu.site` 요청 포함 로그인200 |
| 기존 서비스 및 데이터 보존 | 통과 (`service-protection.json`, `data-preservation.json`, `health.json`) |

공개 브라우저에서는 기존 합성 시범 계정만 사용하고 발주·검수·재고 쓰기를 수행하지 않았다. 기존 사용자 비밀번호를 바꾸거나 계정을 생성하지 않았다. 새 재예측의 실제 추론/변경 이력은 앞선 격리 테스트 결과를 유지하며 이번 공개 서비스에서는 실행하지 않았다. 외부 SMTP 설정도 기존 상태 그대로다.

## 촬영 자료

1920×1080 PNG(모바일 제외):

- `verification/civic-final-20261111/screenshots/01-login.png`
- `verification/civic-final-20261111/screenshots/02-dashboard.png`
- `verification/civic-final-20261111/screenshots/03-menus.png`
- `verification/civic-final-20261111/screenshots/04-mealplan.png`
- `verification/civic-final-20261111/screenshots/05-prediction.png`
- `verification/civic-final-20261111/screenshots/06-inventory.png`
- `verification/civic-final-20261111/screenshots/07-mobile.png`

현재 DB에 오늘의 식단이 없는 경우 빈 상태가 그대로 보인다. 촬영을 위해 실제처럼 보이는 식단·발주·재고 수치를 임의 생성하지 않았다. 실제 계정/운영 비밀값은 스크린샷에 포함하지 않았다. 작업 전용 복원 DB·테스트 cache·네트워크는 소유 라벨을 확인한 뒤 정리했다. 공유 ZIP은 이 배포로 갱신하지 않았다.

## 후속 요청: 촬영용 메뉴명 정리

사용자의 추가 요청으로 Preview의 테스트/모호한 메뉴명5개를 정리했다: PK1 `참치두부조림`, PK2 `참치볶음`, PK4 `계절채소무침`, PK5 `두부구이`, PK6 `두부부침`. 기존 레시피에 있는 참치·두부를 참고했지만 촬영용 명칭이며 실제 조리 표준/영양 검증을 의미하지 않는다. 이름만 트랜잭션으로 변경했고 PK·기존 분류·식단/레시피 연결·기준량·식수·발주·재고/로트는 동일함을 비교 검증했다. 기존명과 전체 메뉴 데이터는 private audit 디렉터리에 백업했으며 변경별 `preview.demo_menu_named` 감사 기록을 남겼다. 업무 데이터를 새로 만들거나 Docker를 재시작하지 않았다. 공개 화면 후속 증거는 `verification/demo-menu-names-20261111/`이다.

## 후속 요청: 11월 전체와 대시보드 촬영 자료 구성

2026-11-11 사용자가 11월전체와 대시보드를 더미 데이터로 채워 달라고 명시 요청했다. Preview에 월90끼(기존2+추가88), 메뉴28, 예시배합42, 합성 식재료24, 발주8·품목16, 재고로그40, 공지2, 오늘조리지시서3을 추가했다. 기존 AI 결과는 유지하고 결측78개만 실제 추론이 아닌 촬영용 합성값으로 명시 저장했다. 현재 대시보드 값은 발주대기3·선택일입고예정3·검수필요12·부족재고4다. 기존 데이터/권한/비밀번호는 변경하지 않았다. 수량·금액은 교육/촬영 예시이며 실제 업무 판단에 사용하면 안 된다. 추가 데이터 목록과 제거 시 주의사항·공개 브라우저 증거는 `verification/november-photo-20261111/README.md`, `manifest.json`, `dashboard-check.json`, `browser-public.json`을 참조한다. 실제 제거는 아직 수행하지 않았다.

## 후속 요청: 파란 배너 제거 및 대시보드 사진 높이 정렬

사용자 촬영 요청으로 `templates/base.html`의 상단 `UI 시범 서비스 · 합성 데이터…` 안내 박스만 제거했다. Preview 격리 설정·회원 승인·CSRF·권한·더미 데이터의 원본 표시와 공지/manifest는 유지한다. 데이터 자체를 실제 실측/실거래로 바꾸거나 AI 추론 결과로 재분류하지 않았다.

식재료 사진은 데스크톱에서 `max-height:230px`에 제한돼 식수표에 맞춰 늘어난 배너 하단에 빈 공간이 발생했다. `frontend/src/ui.css`에서768px 이상에만 높이 제한을 해제하고 `height:100%`, `object-fit:cover`, stretch를 적용했다. 모바일의 기존72px 사진 및 세로 배치는 유지했다. CSS캐시 버전도 갱신했다.

현재 실행 이미지를 기반으로 변경 템플릿/빌드 자산만 포함한 `snp-ui-preview-web:civic-fit-20261111` 및 `snp-ui-preview-proxy:civic-fit-20261111`를 빌드하고 Preview 웹/프록시에 반영했다. DB/cache/mail 및 기존8000/8007/8010 컨테이너ID·시작시각·이미지가 보존됐다. 신규 migration·업무 데이터 수정 없음. 이전 이미지는 별도 태그로 보존했다.

검증: TypeScript/Vite 빌드 성공, 공개 Chromium9개 검증 지점 통과/pageerror0. 데스크톱 사진의 위·아래 경계가 배너 내부와2px 이내 일치, 모바일72px 사진과 가로 넘침 없음 확인. 로그인·메뉴·식단·예측·재고·로그아웃과 모든 확인 화면에서 파란 안내 문구가 없는 것을 확인했다. 이번 CSS/템플릿 변경을 위해 전체 Django 테스트를 다시 실행하지는 않았다.

증거·새 촬영 사진: `verification/banner-removal-20261111/` (`browser-public.json`, `service-protection.json`, `screenshots/02-dashboard.png`).
