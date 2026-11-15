# Civic 고정 UI 및 명시적 재예측 구현 보고서

작업일: 2026-11-11(KST). 브랜치 `feature/ui-redesign-three-modes`, 기준 HEAD `aa256653cb68cbec75b4ad8b58028075644d607f`. 기존 미커밋 수정 및 미추적 `docs_grad/`는 보존했다. 배포·push·운영 DB 변경은 하지 않았다.

## 요구사항과 이전 수정본의 차이

11월 10일 수정본은 기존 결과를 자동 재실행하고 다른 모드 소스를 제거하는 방향이었다. 이번 요청에 따라 다음을 보완했다.

- 최초 예측은 동일 날짜·끼니가 있으면 기존 결과를 반환하고 모델을 다시 호출하지 않는다. 종전 POST 필드 및 URL도 유지한다.
- 별도 `rerun_attendance_prediction`에서만 기존 결과를 실제 모델로 재계산한다.
- 날짜·식사 유형(전체/조식/중식/석식) → 조건 확인 → 이전 예측·모델·참고 메뉴·입력 출처 확인 → 체크박스 동의 및 확인 메시지 → 재예측 순서다. 취소 시 실행하지 않는다. 실행 중 로딩 표시와 동일 폼의 중복 제출 방지가 있다.
- 다른 디자인 모드는 **비활성 원본으로 보존**한다. 런타임에는 이전 Civic 레이아웃·색상 규칙만 적용한다.

## UI

`templates/base.html`의 기본 HTML부터 Civic이며 `static/ui/boot.js`도 Civic으로 고정한다. 예전 Green/Reference 선택값은 정규화하되 튜토리얼 등 다른 저장값은 변경하지 않는다. 로그인·페이지 이동·새로고침·JavaScript 미사용에서도 기본 Civic이 유지된다.

모드 선택·비교 진입점은 사용자 화면에서 제거했다. 이전 비교 URL은 기존 로그인/역할 검사를 거쳐 홈으로 리다이렉트한다. 비교 iframe 예외 미들웨어는 등록하지 않아 프레임 보호를 완화하지 않는다.

원래 `brand.ts`, 모드/비교 템플릿, 미들웨어 소스는 보존했다. 원래 `ui.css`, `main.ts`, `boot.js`, `admin.css`는 `docs/ui-redesign/legacy-three-modes/`에 보관했다. 이 디렉터리를 번들·템플릿에서 읽지 않으므로 다른 모드 스타일이 섞이지 않는다. 기존 3모드 문서는 역사적 기록이다.

메뉴·발주·문서 제목과 버튼의 일출·해·달·트럭·별 등 장식 이모지를 제거했다. 헤더의 중립 색·타이포그래피를 통일하고 폼 라벨 강조색을 정리했다. 검색·수정·삭제 기능, 상태 텍스트/색상, 키보드 포커스는 유지한다. 기존 실제 AI 기능을 설명하는 AI 표기는 제거하지 않았다.

## 재예측 및 정합성

### 최초 예측

`run_attendance_prediction(date, meal_type, menu_text=None)` 인터페이스를 유지한다. 기존 결과가 있으면 건너뛰고 없으면 기존 모델/전처리를 호출한다. 최종 저장에서도 기존 행을 다시 검사하므로 동시 최초 요청이 중복 레코드를 만들지 않는다.

### 명시적 재예측

`rerun_attendance_prediction`은 같은 모델 호출 경로를 사용하고 성공 후 기존 PK를 유지해 저장한다. 모델 파일·학습·전처리 및 실제 추론을 고정값으로 대체하지 않았다.

- `updated_at`, `revision`을 관리하며 기존 JSON 입력 특성의 마지막 예측 시각도 유지한다.
- `PredictionRevision`에 이전/새 예측값·모델명·입력 특성·revision·갱신 시각, 처리자, 기록 시각을 저장한다.
- 예측 행 갱신과 이력 생성은 한 트랜잭션이다. 이력 저장 실패도 전체 롤백한다.
- 기존 정책 mutex를 **짧은 저장 구간에만** 사용하고 revision을 비교한다. 모델 추론 중에는 잠그지 않는다. 동일 revision을 기준으로 동시 재예측하면 한 건만 저장하고 다른 요청에는 충돌을 안내한다.
- 확인 정보는 사용자·날짜·끼니·PK·revision에 바인딩된 서명이며 15분 만료다. 위조·다른 사용자 사용·조건 변경·이미 처리된 확인 정보 재사용을 차단한다. CSRF 및 기존 서버 RBAC를 유지한다.
- 과거 중복 행은 삭제하지 않는다. 화면·집계의 유효 결과는 날짜·끼니별 최신 행이다. 기존 중복 행 정리는 별도 작업이다.
- 여러 끼니를 선택하면 끼니별 트랜잭션으로 저장한다. 일부 실패 시 성공한 끼니만 변경하며 실패한 끼니의 이전 값은 보존하고 안내한다. 하루 전체 원자적 교체를 뜻하지 않는다.

### 확정 데이터 보호

수동 예상·최종 확정 식수·실제 식수·확정 식단·발주·주문 품목·검수·재고 로그는 저장 대상이 아니다. 새 예측을 이미 처리한 업무에 자동 반영하지 않으며 담당자의 별도 검토가 필요하다고 화면에서 안내한다.

### 입력 데이터 설명

현재 경로는 DB 식단을 자동 사용하지 않고 CSV 이력과 학사일정, 기존 메뉴 fallback을 사용한다. 확인 화면은 날짜·끼니·모델 파일·현재 이력의 참고 메뉴를 보여주고 이 제약을 명시한다. 실행 후 실제 전처리된 입력 특성은 예측/이력에 저장한다. 모델 입력 구조를 바꾸거나 정확도가 향상됐다고 주장하지 않는다.

## 변경 파일

- `forecasting/models.py`: 최신 결과 QuerySet, 갱신 시각/revision 및 변경 이력 모델.
- `forecasting/migrations/0003_attendanceprediction_revision_and_more.py`: 기존 행 보존형 스키마 확장.
- `forecasting/services/prediction_service.py`: 최초 예측 중복 방지·명시적 재예측·원자 저장·revision 충돌 검사.
- `forecasting/forms.py`, `forecasting/views.py`: 식사 선택·조건 확인·서명/동의 검사·성공 비교·실패 안내.
- `templates/forecasting/{predict_form,predict_result,prediction_list}.html`: 실행/재예측·로딩·전후 비교·이력 조회.
- `forecasting/services/reporting.py`, `config/views.py`, `procurement/workflow_views.py`: 최신 예측만 조회.
- `frontend/src/{main.ts,ui.css,guide.ts}`, `static/ui/{boot.js,admin.css,build/snp-ui.js,build/snp-ui.css}`: Civic 고정·테마 전환 비활성·장식 정리 및 빌드.
- `templates/{base.html,admin/base_site.html,home.html}` 및 `templates/{meals,procurement,docs}/` 일부: 공통 UI·문구·이모지 정리.
- `config/{settings.py,urls.py}`: 비교 iframe 예외 비활성 및 기존 비교 URL 리다이렉트.
- `frontend/tests/boot.test.mjs`, `integration_tests/{test_ui_modes,test_account_recovery,test_reprediction}.py`: 현행 계약 회귀 테스트.
- `docs/ui-redesign/legacy-three-modes/`: 비활성 복구 참고용 원본.

## Migration 영향과 복구

기존 예측 PK·값·입력 특성·생성일을 유지한다. 기존 행의 revision은 0, 갱신일은 NULL이며 표시 시 기존 생성일을 참고한다. 새로운 이력 테이블은 처음에는 비어 있다. 예측 FK는 PROTECT로 이력 있는 예측의 삭제를 막는다.

격리 DB에만 migration을 적용했다. 실제 Preview 적용 전에는 DB 백업·격리 복원 검증 후 이 migration을 적용해야 한다. 이력이 없는 상태의 역migration과 재적용은 기존 예측 보존 테스트를 포함한다. **이력이 생긴 상태에서는 파괴적 역migration을 명시적으로 거부**한다. 이 경우 스키마/이력을 유지하고 실행 기능을 제한하거나 검증된 백업 복원 절차를 사용해야 한다. 실제 데이터 삭제나 초기화는 수행하지 않았다.

## 실행 결과

증거: `verification/reprediction-civic-20261111/`.

- SQLite 전체: **390개 중 381 통과, 9 건너뜀, 실패 0** (`sqlite.log`). 강화된 기존 발주·검수·재고 불변 assertion까지 재실행했다.
- MariaDB 10.6 전체: **390개 통과, 실패 0, 건너뜀 0** (`mariadb.log`).
- TypeScript/Vite: 빌드 성공 (`frontend-build.log`). JavaScript **20개 통과, 실패 0** (`javascript.log`).
- Chromium: **8개 검증 지점 통과**, pageerror 0 (`browser.json`, `browser.cjs`). 실제 합성 사용자 로그인, 재예측 취소·확인, 기존 모델 추론, 전후 비교, 이력 표시, 두 기존 테마 선택값 정규화, 모바일 메뉴 키보드, JS 없는 Civic 확인.
- 브라우저 후 DB: 예측 PK 1/2/3 유지, 조식만 갱신, 중식20/석식30 유지, 이전10명과 새 값 이력 일치, 수동360/최종351/실측349 유지 (`browser-data-check.json`).
- 기존 서비스 컨테이너 ID·이미지·시작시각·마운트·포트 전후 일치, 실행 상태 유지 (`service-preservation.json`). AI pickle 해시 전후 일치. 이번 작업 라벨의 임시 DB/cache/web/network만 정리 (`cleanup.json`).
- 초기 SQLite 실행에서 전체 모델 실패 시 응답이 종전200에서302로 변한 회귀 1건 발견. 오류 폼을 유지하도록 수정했다 (`sqlite-initial.log`).

명령: 격리 컨테이너에서 `DJANGO_SETTINGS_MODULE=config.test_settings` / `config.auth_mysql_test_settings` 각각 `python -B manage.py check`, `makemigrations --check --dry-run`, `migrate --noinput`, `migrate --check`, `test --verbosity=2`. 기존 의존성 이미지 `snp-ui-preview-web:tutorial-20261106`(Python3.12/Django6.0.3)을 재사용하고 소스를 읽기 전용 마운트했다. 기존 서비스의 DB·캐시는 사용하지 않았다.

프론트엔드: `npm --prefix frontend run build`; `node --test frontend/tests/*.test.mjs integration_tests/smart_order.test.cjs`.

화면 자료는 증거 디렉터리의 `screenshots/`에 있다. 데스크톱1920×1080, 모바일390×844. 브라우저는 독립 합성 DB와 합성 CSV만 사용했고 외부에 서비스하지 않았다. 모델 파일의 실제 추론 경로를 사용했지만 오프라인 기존 텍스트 fallback 환경이므로 AI 정확도나 운영 입력 호환성 평가를 의미하지 않는다.

## 남은 사항

- Preview 배포·실제 DB migration·공개 HTTPS 재검증은 수행하지 않았다. 별도 승인 후 적용해야 한다.
- 실제 초보자/영양사 사용자 인수와 장시간 사용성 검증은 미실시다.
- 기존 개발서버의 연결 종료 로그에서 `accounts/logging_filters.py`가 socket에 request.path를 조회하는 별도 오류가 관찰됐다. 브라우저 기능/pageerror 검증은 통과했으며 이번 범위에서는 해당 로깅 코드를 수정하지 않았다.
- 이 보고서가 11월10일 `REPREDICTION_AND_CIVIC_UI.md`의 자동 재실행/모드 제거/마이그레이션 없음 설명을 대체한다.

## 후속 Preview 적용

2026-11-11 사용자의 별도 Docker 적용 요청으로 공개 Preview에 반영했다. 위의 미배포 설명은 당시 작업 범위다. 현재 배포·백업·데이터 보존·공개 브라우저 결과는 [Preview 배포 보고서](CIVIC_PREVIEW_DEPLOYMENT_20261111.md)를 참조한다.
