# 검수일지·업체현황 참고 양식 및 업무 흐름 보완 (2026-11-22)

## 기준과 사용자 결정

- 브랜치 `feature/ui-redesign-three-modes`, HEAD `da41711dae488768ab56597345478c8b42c73778`.
- 시작 시 기존 Git 변경189개를 확인하고 보존했다. 기존 변경 전체를 이번 작업으로 주장하거나 일괄 커밋하지 않는다.
- 이번 재확인 답변: **현재 AI 참고 → 최종 확정 유지**. 영양사 별도 예상 입력·합성 max는 복구하지 않는다.
- 원본 checkout, 안정 브랜치, 공개 Preview, 운영 계정·업무 DB·볼륨은 수정하지 않는다. 배포·push·계정 변경 없음.

## 1. 참고 파일 분석

원본을 읽기 전용으로 열고 모든 시트를 확인했다. 상세 병합·행 높이·열 너비·인쇄 범위·SHA-256은 `verification/reference-feedback-20261122/reference-structure.json`.

| 파일 | 실제 내용 | 적용 | 차이·한계 |
|---|---|---|---|
| 검수일지(1.9).xlsx | 검수일지 1시트, 97행×24열. A:L / M:X 두 사업장 인쇄 범위. 품목·품명·단위·수량·단가·금액 + 수량평가·신선도·유통기간·온도·반품 및 교환·비고. A4 세로 | 웹 인쇄 12열·세로 정리, 같은 머리글의 Excel 다운로드, 기록된 발주 수량·금액 반영 | 두 사업장을 시스템에 임의 생성하지 않는다. 품질 평가·온도 미기록은 빈칸. 원본 수량·가격·수기 평가를 업무 자료로 적재하지 않는다. WMF 그림은 openpyxl이 읽지 못하므로 원본 이미지 일치 검증 불가 |
| 업체현황(2019.2학기).xlsx | Sheet3, 2017.1학기, 2019.2학기 총3시트. 구분·상호명·거래품목·전화번호·팩스·핸드폰·비고. 같은 분류 세로 병합 | 현재 DB 거래처 검색 결과를 동일7열 Excel로 출력, 같은 분류 병합·A4 세로 | 과거 업체 연락처·이메일 자동 등록/배포하지 않음. 현재 DB·발주 계정 연결 보존. 실제 등록 기준 시트는 사용자 확인 중 |

검수 문서 수량·금액은 **기록된 발주 기준**이며 실납품·합격 수량 및 최종 회계 지급액과 동일하다고 주장하지 않는다. 단가는 포장 단가를 kg 단가로 오표시하지 않도록 기록된 발주금액/기준수량으로 표시한다. 세금10%를 임의 추가하지 않는다.

## 2. 피드백별 구현 상태

| 요구 | 결과 | 코드·검증 |
|---|---|---|
| 검수한 품목 뒤로 | 기존 구현 유지·회귀 검증. 추가로 날짜 필터 시 같은 발주의 다른 날짜 품목이 섞이던 결함 수정 | `procurement/workflow_views.py:inspections`, 신규 날짜 필터 회귀 및 기존 정렬 회귀 |
| 일간 식단 없애기 | 기존 UI 제거 유지. 옛 URL/POST는 호환성 때문에 삭제하지 않음 | 기존 test_late_feedback 주간·메뉴 검증 |
| 주간 식단 일주일 단위 | 기존 월~일7일·월경계·다음주 이동 유지 | 같은 회귀 |
| 공식 등록 파일 | 기존 빈 식단/레시피 XLSX·CSV 4양식 유지 | meals/template_views.py, 업로드 화면의 다운로드, 기존 양식 회귀. 다운로드가 업무 데이터를 생성하지 않음 |
| 식단 기반 발주에 단계 통합 | 기존 최종확정/발주 흐름 유지 + 기간별 예측 요청/상태 표시/AI 셀 갱신 추가. 오래된 ‘이 화면 확정은 참고용’ 안내 수정 | templates/procurement/order_from_mealplan.html, static/js/forecast-range-jobs.js |
| 주문 시작~종료일 기준 예측 | 구현. 금요일→주말→다음 월요일까지 기존 발주 묶음의 실제 식단 ID를 이용. POST 요청만 등록, GET은 조회만 | forecasting/job_views.py, 기존 build_preview 재사용. 금요일 경계 테스트 |
| 식단 입력 후 백그라운드 예측 | 구현(배포 전). DietMenu 저장/삭제 트랜잭션 커밋 후 영속 작업 등록, 독립 worker가 기존 초기 추론 서비스 호출 | forecasting/signals.py, services/job_queue.py, management/commands/process_forecast_jobs.py |
| 날짜별 수동 예측·재예측 | 기존 URL·확인·이력·버전 충돌 경로 유지. 자동 작업이 기존 예측을 덮어쓰지 않음 | 기존 서비스 수정 없음. 기존 회귀 및 실제 worker 호출 |
| 영양사 예상 입력 | 사용자 재확인으로 복원하지 않음 | AI 참고 → 직접 최종확정 유지. 과거 데이터/원본 max 파일 삭제 없음 |
| 업체현황 갱신 | 실제 DB 거래현황 UI 유지 + 참고 양식 Excel. 미분류 업체를 임의로 부식업체로 표시하던 문구 정정 | supplier_views.py, reference_exports.py, supplier_list.html |

## 3. 자동 예측 실행·복구 규칙

- 새 테이블 `ForecastJob`: 날짜+식사 UNIQUE, QUEUED/SUCCEEDED/FAILED, 시도횟수·공개 가능한 오류코드·시간.
- `forecasting/migrations/0004_forecastjob.py`는 새 큐 테이블만 추가. 기존 식단·예측·사용자·발주·검수·재고 행의 변환/삭제 없음.
- 식단 변경은 `transaction.on_commit` 이후 큐 등록. 롤백된 식단은 큐에 들어가지 않음. 큐 등록 장애가 식단 저장을 취소하지 않도록 한다.
- 이미 예측이 있으면 자동 덮어쓰기하지 않는다. 기존 재예측 확인 화면에서 명시적으로 요청해야 한다.
- 처리 시 큐 행 잠금. MariaDB의 SKIP LOCKED로 두 worker의 동일 작업 실행 방지. 작업마다 트랜잭션을 분리하고 프로세스 중단 시 대기 상태로 롤백한다.
- 실패는 FAILED + 일반 오류코드, 수동 재시도는 최대3회. 마지막에 날짜별 수동 예측 화면으로 안내. 오류 본문·비밀값을 상태 API에 노출하지 않는다.
- 최종 확정 식수, 과거 영양사 입력, 재고·발주를 worker가 자동 변경하지 않는다.
- AJAX는 AI 참고 셀과 data-ai-count만 수정한다. 입력 중 최종 인원·기존0명·확정값 유지. AI 가져오기 후에도 명시적 확정이 필요하다.
- 웹 조회 GET은 작업을 만들지 않는다. 기간 예측은 CSRF 보호 POST 버튼. 공급업체의 내부 예측 API 접근 차단.
- 초기 추론 인터페이스 그대로 `run_attendance_prediction(date, meal, menu_text=None)` 사용. **DB 식단 날짜·끼니로 실행 대상을 정한 것이며 현재 모델의 메뉴 입력을 DB 메뉴로 교체한 것은 아니다.** 기존 CSV fallback/특성 계약을 보존했다.
- 격리 실제 추론에서 SBERT 오프라인 캐시 부재로 기존 코드가 텍스트 특성을 제외하는 경고가 있었다. 실제 수치 추론·저장은 성공했지만 메뉴 임베딩 전체 정상 또는 정확도 개선을 뜻하지 않는다.

### 배포 전 준비 (이번 작업에서 실행하지 않음)

1. Preview 최신 DB 백업·격리 복원 검증.
2. 새 migration 검토 후 Preview에만 적용.
3. 현재 코드와 모델 자산을 포함한 Preview 이미지 빌드. 기존 추론 코드·모델은 교체하지 않음.
4. 별도 worker 프로세스: `python manage.py process_forecast_jobs`. 유한 검증은 `--once --limit 100`.
5. `SNP_AUTOMATIC_FORECASTING=1`이 기본. 비활성은0(식단 저장 자동 등록만 끄며, 명시적 기간 요청은 유지).
6. worker가 없으면 대기로 표시하며 성공으로 가장하지 않는다. worker 상태·실패 작업 감시 필요.
7. 공개 서비스 읽기 전용 검증 후 필요 시 승인된 별도 체험 계정으로 업무 검증.

기존 Preview는 아직 이 코드와 새 큐 migration을 사용하지 않는다. 배포 승인 없이 운영 worker/migration/서비스 재시작을 하지 않는다.

## 4. 변경 파일

- 신규: `procurement/reference_exports.py`, `integration_tests/test_reference_documents.py`.
- 수정: `procurement/supplier_views.py`, `procurement/views_new_docs.py`, `procurement/workflow_views.py`, `templates/procurement/supplier_list.html`, `templates/docs/doc_inspection_log.html`.
- 신규: `forecasting/services/job_queue.py`, `forecasting/signals.py`, `forecasting/job_views.py`, `forecasting/management/commands/process_forecast_jobs.py`, `forecasting/migrations/0004_forecastjob.py`, `static/js/forecast-range-jobs.js`, `integration_tests/test_forecast_queue.py`.
- 수정: `forecasting/models.py`, `forecasting/apps.py`, `forecasting/urls.py`, `config/settings.py`, `templates/procurement/order_from_mealplan.html`.
- 기존 문서에 이번 검증 근거를 추가. 원본 Excel·기존 DOCX/HWPX는 변경하지 않는다.

## 5. 테스트 증거

실행 결과는 아래 최종 검증 절에 기록한다. 과거 테스트 결과를 이번 성공으로 대체하지 않는다.

- 첫 로컬 시도: 지정 Conda Python에 Django가 없어 실행 불가. 패키지를 설치하지 않고 기존 Preview 이미지로 전환.
- 집중 테스트 최초: 새 픽스처의 필수 단가 누락1건. NOT NULL 제약을 완화하지 않고 필수 단가 입력으로 수정.
- 전체 테스트 최초: 비특권 컨테이너 사용자가 비공개 참고 파일 디렉터리를 읽지 못해 Cooking 테스트 import ERROR. 파일 권한은 변경하지 않고 격리 테스트 컨테이너만 root로 재실행.
- 브라우저 최초: 내부 전용 Docker network에서 로컬 포트가 publish되지 않음. 작업 소유 브라우저 컨테이너만 별도 localhost publish 네트워크로 재생성. 기존 서비스·네트워크 불변.
- PDF 최초: 화면용 A4 최소 높이가 인쇄에서 빈 페이지를 추가. print에서 min-height를 해제하고 새 테스트 프로세스로 검증.

### 최종 검증 결과

| 검증 | 이번 실행 결과 | 증거 |
|---|---|---|
| 집중 회귀 | 29개:28통과/1건너뜀(SQLite 행 잠금 미지원) | targeted-after.log |
| SQLite 전체 | 561개:550통과/11건너뜀/실패0 | sqlite-full.log |
| MariaDB 전체 | 561개:558통과/3건너뜀/실패0. 동일 작업 두 worker 중복 실행 방지 포함 | mariadb-full.log |
| Django check / migration 불일치 검사 | 두 엔진 통과 | 위 전체 로그 |
| 격리 MariaDB migration | 적용→0003로 역적용→0004 재적용→migrate --check 통과 | mariadb-migration.log |
| JavaScript | node --check 통과 | static/js/forecast-range-jobs.js |
| 격리 Chromium | 6검증 지점 통과, pageerror0. 실제 모델 worker 추론 포함 | browser.json, real-worker.log, screenshots/ |
| 검수일지 인쇄 | 빈 끝 페이지 수정 후 단일 품목 A4 세로1쪽 확인 | print.json, inspection.pdf |
| 날짜 필터 결함 재현 | 수정 전 코드의 임시 overlay에서 같은 테스트 FAIL([다른 날짜 ID,선택 날짜 ID]가 반환). 현재 코드에서는 PASS | date-filter-before.log, targeted-after.log |

기존 545개에 이번 신규16개가 더해진561개이다. 집중 테스트29개는 전체561개 안에 포함되므로 별도 합산하지 않는다. SQLite/MariaDB도 동일 케이스의 엔진별 재실행이다. 인수 테스트가 아니라 개발자 자동화/격리 브라우저 검증이다.

재현 명령: `python3 verification/reference-feedback-20261122/run_regressions.py`.
이 스크립트는 작업 전용 MariaDB/Redis와 network를 생성하고 삭제하며, 기존 서비스에 접속하지 않는다. 현재 호스트의 `snp-ui-preview-web:final-only-20261120`, `mariadb:10.6`, `redis:7-alpine` 이미지가 필요하다. 무작위 테스트 자격증명은 비공개 /tmp 디렉터리에서만 사용한다. 현재 Conda 환경에 Django를 설치하지 않았다.

주문일 조회 버튼은 AJAX로 먼저 CSRF 보호된 큐 등록 POST를 보내고 원래 GET 조회로 이동한다. 단순 북마크/GET 접속은 예측을 시작하지 않는다. 예측 권한이 없는 사용자의 조회는 예측 요청을 보내지 않는다. 재시도 버튼·날짜별 수동 예측도 유지한다.

### 잔여 사항

- 실제 Preview 배포와 worker 구성은 승인 후 별도 수행. 현재 공개 서비스에 반영되었다고 주장하지 않는다.
- 과거 업체 실명·연락처 적재는 사용자 확인 중. 출처 파일을 임의 seed하지 않음.
- 검수의 신선도/온도/반품 평가를 저장하는 새 모델을 만들지 않았다. 기존 미기록 항목은 수기 작성칸으로 남는다.
- 두 사업장 병렬 배치, 원본 WMF 및 도장·상호명 복제는 구현하지 않음. 이 출력은 항목을 참고한 현재 데이터 문서이며 원본과 픽셀 단위 동일하다는 주장이 아니다.
- 현재 모델 CSV fallback/SBERT 캐시 문제는 기존 제한. 모델·특성·max·재학습은 이번 작업에서 변경하지 않음.
- 실제 영양사 인수 및 운영 worker 장애 감시/용량 검증은 후속 작업.

### 최종 보존·정리

- `preservation.json`: 보호 대상8개(Preview5개+8000/8007/8010)의 컨테이너 ID 동일, 두 참고 원본 SHA-256 동일.
- 실제 Preview/운영 DB에 접속하거나 값을 변경하지 않았다. 계정·비밀번호·발주·검수·재고 데이터 보존.
- 이번 작업이 만든 MariaDB/Redis/브라우저 컨테이너, 전용 network, 임시 테스트 자격증명 정리 완료. 남겨진 증거는 합성 자료와 로그/스크린샷/다운로드 문서이다.
- 조회 클릭의 명시적 POST 및 단순 GET 비실행도 별도 Chromium 확인: `query-browser.json`.
- Git 브랜치·HEAD 유지, 원격 push·공개 배포·일괄 커밋 없음. 기존 미커밋 작업과 분리해 최소 파일만 수정했다.


## 배포 상태 갱신 — 2026-11-23

이 문서 작성 이후 사용자 승인을 받아 UI Preview에 검증본을 적용했다. 신규0004 큐 migration 및 forecast-worker 포함. 전체573개 SQLite562통과/11건너뜀, MariaDB570통과/3건너뜀. 공개HTTPS9지점 확인. 실제 더미/중복/카테고리 정리·업체 연락처 적재는 실행하지 않았다. 상세: [Preview 배포 보고서](PREVIEW_FEEDBACK_DEPLOYMENT_20261123.md).
