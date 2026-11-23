# 강훈 피드백 보완 — 2026-11-23

## 기준과 범위

`feature/ui-redesign-three-modes` / HEAD `da41711`. 작업 시작 시 미커밋 변경206개를 확인하고 보존했다. 원본 checkout·sprint-final·공개 Preview 서비스의 재배포나 실데이터 변경은 수행하지 않았다. 실제 Preview에는 카탈로그 **SELECT만 실행**했다.

1차 조사 뒤 사용자가 `docs_grad/picture`에 사진을 추가했다. 이후 사진10장을 모두 직접 확인했다. 사진별 판정과 추가 수정·검증은 [사진 대조 후속 검토](PHOTO_FEEDBACK_REVIEW_20261123.md)를 참조한다. 월간 정산서 사진은10장에 포함되지 않아 기존 격리 PDF 검증과 구분한다.

## 항목별 결과

| 피드백 | 이번 결과 | 미완료/주의 |
|---|---|---|
| 식단 CSV/XLSX 날짜별 정렬 | 업로드 그룹을 날짜→조식→중식→석식으로 정렬하여 저장. 한글 미리보기도 동일 정렬 | 원본 파일을 재작성하거나 기존 DB 식단을 재생성하지 않음 |
| HWP/HWPX 등록 양식 | 실제 ZIP/XML HWPX 빈 주간 양식·다운로드 링크 추가. 빈 양식은 등록 거부, 날짜/메뉴 작성 시 실제 파서로 읽히는 것을 확인 | 원본 바이너리 HWP 생성은 미구현. 한글에서 HWPX→HWP 다른 이름으로 저장 안내. 확장자만 변경하지 않음. XML1.31/구조 검사 통과, 실제 한글2018 열기·인쇄는 미검증 |
| 메뉴/레시피 더미·중복 삭제·오분류 | 읽기 전용 진단 명령 및 실제 Preview 후보 조사. 기존 분류 수정 화면 유지 | 실제 일괄 삭제/병합/분류 변경 미실행. 동명은 같은 레시피/규격이라는 뜻이 아님. 사진·정정 기준과 연결 관계 확인 필요 |
| 1인분 기준량 없으면 발주 불가 | 차단 유지. 해당 메뉴·재료를 표시하고 기준량 수정 화면으로 연결 | 미입력값을0 또는 추정값으로 채우지 않음. 실제 기준량 자료 보완이 필요하며 이 문제를 ‘자동 해결’했다고 주장하지 않음 |
| 기간 설정 예측 | 날짜별 기존 기능 보존 + 별도 기간 예측 화면. 급식 시작/종료일·식사 선택, 작업 상태 조회/실패 재시도 | 기존 주문일 범위 예측과 분리. 실제 등록된 식단만 대상, 최대63일. 큐 worker 배포 필요. 기존 예측 자동 덮어쓰기·최종 확정 없음 |
| 재고현황 식자재 삭제 | CSRF POST·서버 권한 검사. 미사용 마스터만 삭제, 레시피·발주·재고·규격 등 역참조가 하나라도 있으면 차단 | 이력이 있는 품목의 삭제/병합은 별도 보존 정책 필요. 재고0이라고 이력을 삭제하지 않음 |
| 재고/수불 Excel 등록 양식 | 기존 기준정보 importer와 맞는 식재료명/대분류/규격/단위/단가/안전재고/공급업체/비고 빈 XLSX·CSV 양식 제공 | **이것은 기준정보 양식이며 수불 거래 일괄등록이 아님.** 현재 수불 거래 bulk importer가 없으므로 별도 설계·구현이 남음. 일반 재고 입출고 화면 유지 |
| 업체 추가 | 지정 시트 검증→미리보기→신규 연락처만 등록하는 명령. 실제2019.2학기 시트8곳을 격리 DB에 적용·재실행 검증 | 공개 Preview에는 아직 적재하지 않음. 동명 기존 연락처/계정 보존, 로그인 계정 자동 생성0. 신규 연락처는 관리자 계정 연결 전 발주 계정이 아님 |
| 기간별 조리지시서 비고 | 규격·메뉴 조리정보를 비고에 자동 합치던 처리 제거. 명시적으로 저장한 재료별 비고만 표시 | 기존 DB에 사용자가 저장한 문구는 삭제하지 않음. 다른 조리정보/규격 계산 기능 유지 |
| 주간발주서/월간 정산서 깨짐 | A4 공통 문서 스타일. 고정높이·절대 위치 제거, 표/반복 머리글/행 분리/요약 배치 보완. 월간 빈 행 colspan5 정정 | 이후 사진 대조로 주간발주서 오른쪽 잘림 확인. 월간 사진은 미제공. 실제 회계·과세 정책 변경 없음 |

## 실제 자료 진단 (읽기 전용)

- 메뉴1,126개, 정규화한 동명 후보1그룹, 명시적 더미 접두어 후보0개.
- 식재료1,401개, 정규화한 동명 후보162그룹, 더미/검증 접두어 후보9개. 9개 후보는 조사 시 역참조가 없었으나 **이번 작업에서 삭제하지 않았다**.
- 기준량 미입력 레시피2,918개. 카테고리 빈 값은0개지만 이것이 오분류가 없다는 뜻은 아니다.
- `verification/kanghoon-feedback-20261123/catalog-summary.json`은 집계만 포함. ID/이름/참조 상세는 Git 제외 비공개 `.ui-preview/audit/kanghoon-feedback-20261123/catalog-before.json`에 보관.
- `python manage.py audit_catalog_feedback`: 읽기 전용 후보 조사. 기존 `audit_ingredient_duplicates`의 동의어/참조 진단도 유지.
- 레시피에 N인분 배합량/기준 인원/실제 단위가 없는 경우 1인분 양을 수학적으로 결정할 수 없다. 근거 없는 나눗셈이나 추정값으로 발주 제한을 우회하지 않는다.

## 업체 등록 사용법 (실제 Preview에서 미실행)

검토: `python manage.py import_supplier_contacts 'docs_grad/업체현황(2019.2학기).xlsx' --sheet '2019.2학기'`

적용 승인·최신 백업/복원 검증 후에만 같은 명령에 `--apply`를 추가한다. 시트를 생략할 수 없다. 과거 다른 학기와 자동 합치지 않는다. 기존 이름을 발견하면 덮어쓰지 않고 보존한다. 상호·연락처만 등록하며 비밀번호/권한/업체 소속을 만들거나 변경하지 않는다. 신규 거래처와 승인된 업체 계정 연결은 기존 관리자 절차로 처리한다.

## 변경 파일

- 식단/양식: meals/views_extra.py, meals/hangul_import.py, meals/template_views.py, meals/assets/snp_mealplan_template_v1.hwpx, templates/meals/mealplan_bulk_upload.html, templates/inventory/ingredient_upload.html.
- 삭제: inventory/catalog_views.py, inventory/urls.py, templates/inventory/ingredient_list.html.
- 기간 예측: forecasting/job_views.py, forecasting/urls.py, templates/forecasting/{predict_form,period_prediction}.html.
- 기준량 안내: procurement/views.py, templates/procurement/order_from_mealplan.html.
- 조리지시서: procurement/team_document_views.py.
- 문서: static/css/business_documents.css, templates/docs/{weekly_procurement_report,doc_monthly_settlement}.html.
- 업체/진단: procurement/supplier_reference.py, procurement/management/commands/import_supplier_contacts.py, meals/management/commands/audit_catalog_feedback.py.
- 회귀: integration_tests/test_kanghoon_feedback.py. 추가 migration 없음(이전 미배포ForecastJob0004는 여전히 배포 시 필요).

## 이번 실제 테스트

- SQLite569개:558통과/11건너뜀/실패0.
- MariaDB569개:566통과/3건너뜀/실패0. check·makemigrations --check --dry-run 및 격리 migration 적용/역적용/재적용 통과.
- 기존561개+신규8개. 두 DB 실행·추가 집중 실행을 고유 테스트 수로 중복 합산하지 않는다.
- 신규 검증: 날짜 우선 정렬, 실제HWPX 다운로드/패키지, 기존 importer 양식 머리글, 미사용 삭제/입고·레시피 연결 삭제 차단, 공급업체 권한 차단, 급식일 기간 큐 생성, 업체 미리보기/적용/재실행/기존 정보 보존.
- 기존 실제 XLSX의2019.2학기8곳: 격리 미리보기8→적용8→재적용0, 사용자 수 불변. source8개를 운영 데이터에 넣은 것이 아님.
- HWPX 구조 strict 검사 통과. 빈 파일 등록 거부 및 메모리에서 실제 날짜/메뉴를 채운 후 1개 식사 파싱 확인. 한글 프로그램에서 직접 열기는 미검증.
- 격리 Chromium: 기간 요청/상태 표시, HWPX 다운로드, 연결 품목 삭제 차단 메시지, 문서 화면/인쇄 확인. pageerror0. 이 화면의 기간 작업은 실제 모델 추론까지 실행하지 않았으며 기존 전체 회귀의 모델 smoke와 구분.
- 단일 품목: 주간·월간 각각 A4 1쪽. 61품목: 주간3쪽·월간4쪽, 마지막060번 품목과 빈 끝 페이지 없음 확인. 실제 다중 데이터·페이지 분할까지 확인했으나 모든 사용자 프린터를 검증한 것은 아님.
- 증거: verification/kanghoon-feedback-20261123/의 전체 로그, browser.json, multipage-print.json, PDF, screenshots/. JS 로직 변경은 없어 JS 스위트는 별도 재실행하지 않음.

## 남은 작업과 적용 상태

1. 더미·중복·오분류 후보를 사용자/영양사와 확정하고 보존·통합 방안을 검토. 이름만 보고 제거하지 않음.
2. 실제 기준량 또는 N인분 원본을 확보하여2,918개 미입력 레시피 보완. 우선 전시/실제 사용할 메뉴부터 처리.
3. 실제 수불 거래 일괄등록의 거래일·단위·대상 식재료 식별·중복 방지·lot/검수 연계·과거거래 대사 설계.
4. 원본 HWP 파일 제공은 네이티브 한글 변환 환경 또는 한글에서 저장이 필요.
5. Preview 최신 백업/격리 복원, 기존 미배포0004와 worker를 포함한 배포 계획 및 승인 후 적용. 업체 실제 DB 반영도 이 단계에서 수행.

**이번 작업은 로컬 구현·격리 검증이며 공개 Preview 배포가 아니다.** 안정 브랜치·운영 DB·계정·모델 파일 변경 및 원격 push 없음.

### 최종 추가 검증·정리

- 최종 HWPX 및 양식 변경 후 관련31개 집중 테스트 전부 통과(전체569개와 중복 합산하지 않음).
- `git diff --check` 통과. HWPX strict 검사 오류/경고0.
- 작업 전용 DB·Redis·브라우저 컨테이너 및 network, 테스트 자격증명 정리. 실제 카탈로그 조사 비공개 파일은 사용자 검토를 위해 보존.
- `preservation.json`: 기존8개 서비스 컨테이너 ID가 이전2026-11-22 기준 기록과 동일. 이번 작업이 기존 컨테이너를 교체·재시작하지 않음.
- 현재 브랜치·HEAD 유지, 기존 미커밋 변경 보존, 새 커밋/원격 push/배포 없음.


## 배포 상태 갱신 — 2026-11-23

이 문서 작성 이후 사용자 승인을 받아 UI Preview에 검증본을 적용했다. 신규0004 큐 migration 및 forecast-worker 포함. 전체573개 SQLite562통과/11건너뜀, MariaDB570통과/3건너뜀. 공개HTTPS9지점 확인. 실제 더미/중복/카테고리 정리·업체 연락처 적재는 실행하지 않았다. 상세: [Preview 배포 보고서](PREVIEW_FEEDBACK_DEPLOYMENT_20261123.md).
