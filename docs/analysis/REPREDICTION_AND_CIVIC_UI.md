> 후속 요청으로 변경됨: 현재 구현·migration·검증 결과는 [2026-11-11 보고서](REPREDICTION_CIVIC_IMPLEMENTATION.md)를 참조하세요. 아래는 11월10일 당시 기록입니다.

# 재예측 저장 및 공공기관형 UI 단일화

검증일: 2026-11-10(KST). 작업 브랜치: `feature/ui-redesign-three-modes`, 시작 HEAD `aa256653cb68cbec75b4ad8b58028075644d607f`.

## 요청 및 적용 범위

- 기존 날짜의 AI 예측을 다시 실행하고 성공한 끼니의 결과를 갱신한다.
- 공공기관형(Civic)만 제공한다. Green/Reference 선택·레이아웃·비교 화면 코드를 제거한다. 과거 3모드 요구사항은 이번 사용자 요청으로 대체됐다.
- 해·달·일출·트럭·상자·별 등 장식용 이모지를 템플릿에서 제거하고 텍스트 중심 업무 UI를 유지한다. 실제 AI 예측 기능과 그 의미를 설명하는 표기는 유지한다.
- 공개 Preview 배포, 실제 DB 수정, 원격 push는 수행하지 않았다. 기존 `docs_grad/` 미추적 자료는 수정하지 않았다.

## 변경 사항

| 영역 | 관련 파일 | 결과 |
|---|---|---|
| 재예측 저장 | `forecasting/services/prediction_service.py` | 날짜·끼니별 최신 행을 갱신하며 기존 PK와 생성일은 유지. 모델 추론 성공 후에만 저장. 마지막 예측 시각은 기존 JSON 메타데이터에 기록 |
| 중복·동시 요청 | 위 서비스, `forecasting/models.py` | 기존 정책 mutex의 짧은 저장 트랜잭션으로 최초 생성/갱신을 직렬화. 추론 중에는 잠그지 않음. 기존 중복 행은 삭제하지 않고 최신 행만 유효 결과로 표시 |
| 재예측 화면 | `forecasting/views.py`, `templates/forecasting/{predict_form,predict_result,prediction_list}.html` | 기존 결과가 있어도 세 끼니 재실행. 결과 목록에서 날짜가 선택된 다시 예측 링크 제공. 실패한 끼니는 기존 값 유지·경고 표시 |
| 관련 조회 | `forecasting/services/reporting.py`, `config/views.py`, `procurement/workflow_views.py` | 과거 중복 행이 목록·달력·보고·대시보드·식수 참고값에 중복 반영되지 않도록 최신 결과 선택 |
| Civic 고정 | `templates/base.html`, `static/ui/boot.js`, `frontend/src/{main.ts,ui.css}`, `static/ui/build/` | HTML 기본값과 JS를 Civic으로 고정. 과거 브라우저 선택값을 Civic으로 정규화하며 튜토리얼 저장값은 보존. 모드 선택 버튼 제거 |
| 관리자 UI | `templates/admin/base_site.html`, `static/ui/admin.css` | 별도 Django 관리자 권한 구조를 유지하면서 Civic만 표시 |
| 폐기 코드 | `frontend/src/brand.ts`, `templates/ui/{compare,mode_switcher}.html`, `config/ui_preview.py` 삭제 | 비교 iframe/테마 전환 코드 제거. 기존 비교 URL은 로그인·권한 검사를 유지한 채 홈으로 리다이렉트. 프레임 보호는 DENY 유지 |
| 장식 제거 | `templates/{meals,procurement,forecasting,docs}/` 일부, `templates/home.html`, `frontend/src/guide.ts` | 업무 제목·버튼의 이모지 제거, 대시보드 문구 정리. 기존 URL·폼 이름·업무 동작 유지 |
| 회귀 테스트 | `integration_tests/test_reprediction.py`, `test_ui_modes.py`, `test_kanghoon2.py`, `test_account_recovery.py`, `frontend/tests/boot.test.mjs` | 신규 요구에 맞는 재현·회귀 검증. 종전 3모드/재예측 차단을 요구하던 assertion만 새 계약으로 변경 |

DB 필드·migration 추가 없음. 기존 모델 파일 및 추론 전처리/알고리즘 변경 없음. 영양사 수동 예상·최종 확정·실제 식수, 주문·재고는 재예측 저장 대상이 아니다. 성공한 끼니만 갱신하므로 일부 실패 시 하루 전체가 원자적으로 교체되는 구조는 아니다. 동시에 실행한 예측은 저장이 마지막으로 완료된 결과가 유효하다.

## 실행 검증

증거: `verification/reprediction-civic-20261110/`.

| 검증 | 실제 결과 | 증거 |
|---|---|---|
| 수정 전 재현 | 기존 결과가 있는 날 실행 차단 및 일부 끼니 건너뜀, 2건 실패 확인 | `before.log` |
| 관련 Django 테스트 | 48개 중 46 통과, 2 건너뜀 | `targeted.log` |
| 최초 전체 SQLite | 381개 중 1 실패, 9 건너뜀. 계정 복구 화면의 옛 3모드 assertion 불일치 | `sqlite-initial.log` |
| 최종 전체 SQLite | **381개: 372 통과, 9 건너뜀, 실패 0** | `sqlite.log` |
| 최종 전체 MariaDB 10.6 | **381개 모두 통과, 실패 0**. 최초 생성 및 재예측 저장 동시 요청 포함 | `mariadb.log` |
| Django check / migration drift / migrate | 두 DB 환경 모두 성공, 새 migration 없음 | 위 두 로그 |
| TypeScript·Vite | 빌드 성공 | `frontend-build.log` |
| JavaScript | **20개 통과, 실패 0** | `javascript.log` |
| Chromium | 6개 검증 지점 통과, pageerror 0 | `browser.json`, `browser.log`, `browser.cjs` |
| 브라우저 후 DB | PK 1/2/3 유지·3건 갱신, 수동360/최종351/실측349 유지, 재고로그·발주0건 유지 | `browser-data-check.json` |
| 기존 서비스 보호 | 컨테이너 ID·이미지·시작시각·마운트·포트 동일, 실행 중 유지 | `service-preservation.json` |
| AI 파일 보호 | pickle SHA256 전후 일치 | `model-hashes-before.json`, `model-hashes-after.json` |
| 자원 정리 | 이번 작업의 라벨이 있는 임시 web/DB/cache/network만 삭제 | `cleanup.json` |

실행: 기존 `snp-ui-preview-web:tutorial-20261106` 의존성 이미지에 소스 읽기 전용 마운트, Python 3.12/Django 6.0.3. 각각 `DJANGO_SETTINGS_MODULE=config.test_settings` 및 `config.auth_mysql_test_settings`로 `python -B manage.py check`, `makemigrations --check --dry-run`, `migrate --noinput`, `migrate --check`, `test --verbosity=2` 실행. 운영 설정·DB를 사용하지 않았다.

JS/빌드: `npm --prefix frontend run build`; `node --test frontend/tests/*.test.mjs integration_tests/smart_order.test.cjs`.

브라우저는 격리 MariaDB 합성 사용자와 `deploy/ui-preview/ai_data/` 합성 이력만 사용했다. 기존 세 모델로 2026-11-12 예측을 재실행하고 성공 메시지·재조회·DB를 확인했다. 오프라인 환경의 기존 텍스트 피처 fallback을 사용했으며 이는 예측 정확도 평가가 아니다. 내부 네트워크에서는 루프백 게시 포트 접근이 되지 않아 호스트에서 임시 컨테이너 사설 IP로 접근했다. 공개 도메인 검증은 수행하지 않았다.

### 스크린샷

- `screenshots/civic-login-desktop.png`
- `screenshots/civic-dashboard-desktop.png`
- `screenshots/civic-reprediction-form.png`
- `screenshots/civic-reprediction-results.png`
- `screenshots/civic-mealplan-desktop.png`
- `screenshots/civic-dashboard-mobile.png`

상기 경로는 증거 디렉터리 기준이다. 데스크톱 1920×1080 및 모바일 390×844. 모바일 전체 페이지 넘침 없음, 메뉴 Enter/Escape 조작 확인. JavaScript 비활성 로그인도 Civic 기본값 확인. 실제 사용자 인수 테스트를 수행한 것은 아니다.

## 제한 및 후속 작업

- 공개 `ui.jinnuu.site`는 기존 버전 그대로다. 이번 수정은 로컬 코드·격리 환경에만 반영했다. 배포는 별도 승인 후 Preview 전용 빌드/배포 및 공개 HTTPS 검증 필요.
- 테스트 개발서버 종료/연결 처리 중 기존 `accounts/logging_filters.py`가 socket을 HTTP request로 간주하는 로그 오류가 관찰됐다. 브라우저 동작/pageerror 및 저장 검증은 통과했으나, 이 별도 로깅 문제는 이번 UI 범위에서 수정하지 않았다.
- AI 모델 정확도·재학습·실제 급식 업무의 사용자 인수는 이번 검증 범위가 아니다.
- 과거 3모드 설계 문서·스크린샷은 역사적 기록으로 보존하며 현재 UI 제공 범위를 의미하지 않는다.
