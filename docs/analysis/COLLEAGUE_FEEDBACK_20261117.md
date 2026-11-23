# 동료 검토 피드백 수정·검증 (2026-11-17)

작업 브랜치 `feature/ui-redesign-three-modes`, HEAD `da41711`. 기존 미커밋 수량 표시 개선·시연 seed·AGENTS 변경 등을 보존한 상태에서 수정했다. 이 작업은 **로컬 코드와 격리 DB 검증**이며 공개 Preview 배포·실제 DB 수정·push는 하지 않았다.

## 12개 항목 확인 및 반영

| ID | 피드백 | 확인한 원인/현황 | 수정 및 검증 |
|---|---|---|---|
| FB01 | 식사 재고 차감 날짜·끼니 선택 즉시 반영 | GET 필터에 change 제출 동작 없음 | 날짜·끼니 change 시 GET 조회. 수동 미리보기 버튼 유지. 브라우저 날짜/끼니 변경 및 GET으로 재고 로그가 생성되지 않음 확인 |
| FB02 | 예측 결과의 입력 feature 제거 | `predict_result.html`에서 입력 JSON을 그대로 표시 | 해당 카드만 제거. 모델명·예측값·변경 이력과 서버 저장 데이터는 유지. 내부 특성 문자열이 HTML에 없는지 테스트 |
| FB03 | 납품·검수 날짜 표시 | 목록은 품목·수량 중심이며 날짜 열 없음 | 발주일·납품 예정일·검수일 추가, 상세 화면에 요청일/검수 시각 추가. 반복 납품은 회차별 최근 검수 시각으로 집계. 날짜 필터의 실제 의미를 요청일(식단일)로 정정 |
| FB04 | 발주 명세서 최종 지급액 UI | 본문8열인데 최종 행은5+1=6열, 과도한 빨간 대형 문구 | 7+1=8열 일치. `최종 지급액 (정산 검토)`와 중립적인 미확정 상태/설명으로 표시. 세금 정책을 임의 확정하지 않음 |
| FB05 | 식재료 산출 데이터 조회 실패 | 현재 Preview의 당일 계산은13품목·3끼·오류없음으로 확인. 원래 실패 날짜/끼니는 미확인. 기존 화면은 미확정/레시피 누락 오류를 표시하지 않았고 잘못된 날짜는 예외 발생 | 날짜·끼니 선택, 단위별 필요량/현재고/안전재고/부족량 전체 표시. 최종 확정 식수 기준임을 명확히 표기. 미확정/레시피/단위 오류와 해결 링크 표시, 잘못된 날짜400. 오류·부족분 없음일 때 발주 이동 제한. 원래 동료의 실패 조건은 추가 확인 필요 |
| FB06 | 식자재 기준정보 현재 잔량 없음 | View는 재고를 계산하지만 목록에는 안전재고만 렌더링 | 기존 `calc_stock`으로 현재고·재고 단위·부족 상태 추가. 입고5/출고2→현재고3kg 테스트 |
| FB07 | 월간 식단표 날짜 높이 불일치 | 메뉴 수에 따라 버튼 내용이 세로 정렬되고 날짜 줄 높이가 다름 | 셀 상단 정렬, 버튼 세로 배치, 날짜 줄28px 고정. 같은 주7개 날짜의 상단 위치2px 이내 일치 확인 |
| FB08 | 주간 예측 보고서 메뉴 열 폭/겹침 | 9열 고정 표에서 일부 px 폭과 나머지 자동 폭 혼재 | 메뉴29% 등9열 전체 폭 배분·헤더 줄바꿈. 화면/인쇄를 A4가로로 맞춰 모든 열 표시. 첫 시안의 스크롤에 의한 오른쪽 열 잘림도 시각 검토 후 수정. 서명란 인쇄 시 일반 흐름으로 유지 |
| FB09 | 하루 단위 최종 식수 확정 | 기존 한 식사씩 저장만 가능 | 해당 날짜 등록 식사 일괄 확정 폼/서비스 추가. 트랜잭션·행 잠금,0명 허용. 한 끼라도 잘못된 입력/사용완료면 전체 저장 중단. 기존 개별 저장 경로와 발주 재검토 처리 유지 |
| FB10 | 식수 화면 석식·조식·중식 순서 | 문자열 가나다순 정렬 | dropdown과 목록에 조식0/중식1/석식2/기타3 순서 적용. 목록은 날짜 최신순, 같은 날짜 내 조·중·석 |
| FB11 | 예상 인원에 AI 값 제안 | 직접 입력 폼에 선택 식사의 AI 참고값 연결 없음 | 식단 선택 시 AI 참고값을 예상 입력란에 제안하고 기존 직접 예상과 구분 안내. GET 선택만으로 DB/최종 식수가 바뀌지 않음. AI 미생성 시 기존 직접 예상값 유지 |
| FB12 | 공급업체 수주·납품 관리403 | 실제 Preview에서 소속 확인 대기 계정 존재. `portal_orders`가 바로 권한 예외 발생. 확인 완료된 공급업체 경로 자체는 정상 | 소속 대기 HTML 목록에 승인 안내200 제공. 데이터 API는403, 상세/다운로드/회차 접근도 기존 제한 유지. 확인 완료 업체는 자기 발주200·타 업체ID404 확인. 자동 소속 승인이나 권한 확대는 하지 않음 |

FB05/12는 동료가 사용했던 정확한 날짜·끼니와 계정 아이디를 추가 요청했다. 확인 전에는 해당 원래 조건의 장애가 모두 해결됐다고 단정하지 않는다.

## 구현 파일

- `forecasting/views.py`, `templates/forecasting/{predict_result,required_ingredient_list}.html`
- `procurement/{workflow.py,workflow_forms.py,workflow_views.py,portal_views.py}`
- `templates/workflow/{headcounts,inspections,form}.html`
- `templates/inventory/ingredient_list.html`, `templates/meals/deduct_inventory_preview.html`, `templates/procurement/order_detail.html`, `templates/docs/weekly_forecast_report.html`
- `frontend/src/ui.css`, `static/ui/build/snp-ui.css`, `templates/base.html`의 CSS 캐시 버전
- `accounts/logging_filters.py`: 브라우저 검증 중 발견한 아래 오류 수정
- `integration_tests/test_colleague_feedback.py` 신규21건, `test_supplier_portal.py`의 대기 화면 계약 수정, `test_exhibition_quality.py`의 backend 범위 명시

모델·migration·기존 AI 모델/전처리·실제 계정 상태·실제 발주/검수/재고 변경 없음. 원래 단일 식사 POST 및 튜토리얼의 레거시 POST URL도 유지한다.

## 추가 발견과 처리

개발 서버에서404 등 요청 오류를 기록할 때 `RecoveryRedactionFilter`가 socket을 HttpRequest로 간주해 `AttributeError`를 발생시켰고 브라우저 API 연결이 끊겼다. 실제 재현 후 `getattr(request,'path','')`로 처리해 socket이 섞여도 로그 처리 자체가 실패하지 않도록 했다. 복구 링크 토큰/HTTP 요청 정보의 기존 마스킹은 별도 회귀 테스트로 유지했다.

새 UI 계약에 따라 소속 대기 HTML 목록의 기존403 assertion을 안내 화면200 및 주문 데이터 비노출 assertion으로 바꾸었다. 상세·Excel·JSON의403과 타 업체404 검증을 삭제하지 않았다.

기존 미커밋 전시 seed는 의도적으로 `/tmp` SQLite만 지원한다. 그 성공 테스트3개를 MariaDB에서 실행하면 명령 자체가 거부하도록 설계되어 있으므로 MariaDB에서는 범위를 명시해 skip했다. 비격리/다른 DB에서 명령이 거부되는 검증은 두 backend에서 유지한다. 명령의 보호 조건을 완화하지 않았다.

## 실행 결과

모든 쓰기는 새 작업 전용 DB와 합성 계정에서 수행했다. 실제 Preview는 코드 경로/계산 결과·소속 상태의 읽기 전용 점검만 했다. Python3.12/Django6 의존성 이미지와 읽기 전용 소스 mount, 새 내부 네트워크의 tmpfs MariaDB10.6/Redis 사용. 로컬 Conda 환경에 Django가 없었으며 시스템/Conda 패키지를 변경하지 않았다.

| 검증 | 실제 결과 | 증거 |
|---|---|---|
| 수정 전 신규14개 | 3통과·10실패·1오류 | `before.log` (HTML/토큰 진단은 비공개 보관) |
| 첫 관련14개 | 모두 통과 | `targeted.log` |
| 전체 SQLite | **418개:409통과·9건너뜀·실패0** | `sqlite.log` |
| 전체 MariaDB | **418개:415통과·3건너뜀·실패0** | `mariadb.log` |
| 최종 회차 검수일 보완 후 관련 회귀 | SQLite/MariaDB 각각 **63개:60통과·3건너뜀·실패0** | `sqlite-related-final.log`, `mariadb-related-final.log` |
| Django check/migration drift/migrate | 두 DB 환경 성공, 새 migration 없음 | 위 로그 |
| TypeScript/Vite | 빌드 성공 | `frontend-build.log` |
| JavaScript | **20통과·실패0** | `javascript.log` |
| Chromium 업무 흐름 | **13개 검증 지점 통과**, pageerror0 | `browser.json`, `browser.cjs` |
| 브라우저 후 데이터 | 일괄 확정25/35/45, 재고50kg·재고로그1개 유지, 자동 차감/입고 없음 | `browser-data-check.json` |
| 인쇄 | A4가로 PDF1페이지 생성, 9열/메뉴 폭 확보 | `weekly-forecast.pdf`, `screenshots/06-weekly-forecast.png` |

검증 폴더는 `verification/colleague-feedback-20261117/`이다. 전체418개와 최종 관련63개는 **중복되는 케이스**이며 합산하지 않는다. 브라우저13개는 체크포인트 수로 Django 테스트 수에 더하지 않는다. SQLite의 row-lock 동시성 검증은 건너뛰며 MariaDB 전체 회귀에서 확인했다. MariaDB의3skip은 SQLite 전용 전시 seed 성공 테스트다. 신규 테스트만 따로 합산하면21개이며 기존418개에 포함된다.

실행 명령(각각 `DJANGO_SETTINGS_MODULE=config.test_settings` / `config.auth_mysql_test_settings`):

```sh
python -B manage.py check
python -B manage.py makemigrations --check --dry-run
python -B manage.py migrate --noinput
python -B manage.py migrate --check
python -B manage.py test --verbosity=2
python -B manage.py test integration_tests.test_colleague_feedback integration_tests.test_deliveries integration_tests.test_exhibition_quality --verbosity=2
npm --prefix frontend run build
node --test frontend/tests/*.test.mjs integration_tests/smart_order.test.cjs
```

브라우저는 실제 합성 계정으로 로그인해 하루 확정 입력/저장/재조회, GET 필터 갱신, 현재고, raw feature 비노출, 날짜 표시, 명세서8열, 달력 날짜 정렬, 주간 보고서/인쇄, 모바일, 미확인 공급업체 안내 및 업체 간 접근 제한을 검증했다. 운영 계정 로그인/실제 발주·검수·재고 쓰기는 하지 않았다. 실제 동료/영양사 사용자 인수는 미실시다.

## 보존 및 남은 작업

시작 시 `.gitignore`, `AGENTS.md`, 수량 표시 관련 View/Template, 전시 seed/test 등이 이미 수정 중이었다. 원본을 작업 전 `/tmp/snp-feedback-20261117/before/`에 보관했다. 업무 View·공통 캐시 버전·검수 Template는 필요한 부분만 덧붙였고, 관련 없는 기존 수정 파일들은 byte 비교로 그대로임을 확인했다(`preexisting-work-preservation.json`). 기존 검증 자료와 비공개 백업은 삭제하지 않았다.

- **공개 Preview에는 아직 적용하지 않았다.** 기존 서비스/DB/볼륨/터널 유지. 적용 요청 후 Preview 전용 이미지 빌드·배포·공개 HTTPS 재검증 필요.
- 정확한 산출 실패 조건/공급업체 계정의 상태 확인은 답변 대기다. 관리자의 소속 승인·운영 계정 권한 변경은 하지 않았다.
- 긴 식단명이 다수인 실제 일주일 전체 인쇄, 실제 영양사 업무 소요시간/사용성은 추가 확인하면 좋다.
- 이번 변경과 기존 미커밋 작업이 함께 남아 있다. 자동 commit/push/안정 브랜치 병합은 수행하지 않았다.

마지막 보존 점검에서8000/8007/8010 및 Preview 전체 컨테이너의 ID·이미지·시작시각·마운트·포트·실행 상태가 같음을 확인했다(`service-protection.json`). AI pickle SHA256도 전후 동일했다. 이번 작업 라벨의 임시 web/DB/cache/network만 정리했다(`cleanup.json`).

## 후속: 공개 Preview 반영 완료

사용자가 동료의 미반영을 알린 후 Preview 전용 Docker에 실제 반영했다. 위 미배포 설명은 로컬 검증 당시의 상태다. 현재 공개 검증·보류 CSV 제외 후 실제 배포 대상429개 회귀·데이터/서비스 보존 결과는 [실제 배포 보고서](FEEDBACK_PREVIEW_DEPLOYMENT_20261117.md)를 따른다.


## 2026-11-19 식수→재고·수불 연결 추가 검증

[상세 재검증 보고서](HEADCOUNT_TO_INVENTORY_AUDIT_20261119.md) 참조. 신규10개를 포함한 전체500개 검사: SQLite490통과·10skip, MariaDB497통과·3skip, 실패0. JS16통과. 격리 Chromium8개 검증 지점 및 DB 재조회로 AI100명·최종80명, 출고8kg/80개, 잔량12kg/120개와 선택일 수불 일치를 확인했다. 이번 수정은 로컬이며 Preview 미배포다. 실제 Preview 기존 거래 날짜 불일치2건은 수정하지 않았다. 기존 시험 결과를 대체하거나 서로 다른 DB 실행 수를 합산하지 않는다.
