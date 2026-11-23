# 식수 예측→확정→발주→재고·수불 연결 재검증 — 2026-11-19

## 결론 / 적용 상태

현재 Preview를 읽기 전용으로 조사하고 격리 DB에서 업무 흐름을 재현했다. 단순히 예측 인원이 재고·수불에 표시되지 않는다는 이유로 AI 값을 재고에 자동 반영하지 않았다. **예측과 최종 확정, 실제 입고·사용 기록은 서로 다른 데이터다.**

실제 연결·집계 결함을 확인해 로컬 코드에 수정했다. 이번 수정은 아직 Preview에 배포하지 않았고 실제 DB 기록을 변경하지 않았다. 기존 데이터의 식사 차감 기록2건에는 설명의 급식일과 transaction_date가 다른 현상이 확인됐다. 기존 기록을 임의 보정하지 않았다.

브랜치 feature/ui-redesign-three-modes, HEAD da41711. 시작 시 미커밋/미추적136항목을 보존했다. 이전 배포 상태와 이번 로컬 변경을 구분한다.

## 현재 실제 데이터의 읽기 전용 확인

- 현재 AI 예측90건 모두 같은 날짜·끼니 식단과 연결 가능.
- 이 중 최종 식수 미확정13건, 최종 값 존재77건. 사용 완료 플래그가 있는 연결 식단은1건.
- 재고 로그: 입고35 / 출고15 / 폐기1건.
- 식사 차감 설명에 급식일이 기록된 로그2건 모두 설명 날짜와 거래 날짜가 달랐다. 이 조회는 원문·사용자 정보 없이 개수만 보관했다.
- final_headcount가 있는데 is_confirmed=False인 실제 식단은0건. 현재 화면별 확정 판단 조건의 잠재적 불일치는 있으나 실제 장애라고 단정하지 않는다.

13건이 모두 동료가 제보한 장애라는 뜻은 아니다. 제보 당시 계정·날짜·끼니가 없으므로 동일 장애와의 직접 대응은 확인 불가다. 다만 재현된 코드 결함 및 실제 거래 날짜 불일치는 별도 증거가 있다.

## 단계별 연결과 판정

| 연결 | 사용하는 값/기록 | 확인 결과 |
|---|---|---|
| AI 추론→예측 저장 | AttendancePrediction, 날짜/영문 meal_type | 기존 실제 모델 회귀 유지. 이번 브라우저는 합성100명 기록 사용 |
| 예측 화면→최종 식수 | DietPlan, 한글 meal_type | 기존 결과 버튼이 확정 단계를 건너뛰는 듯한 문구. 확정 화면으로 날짜·끼니·AI 제안 링크 추가 |
| 하루 일괄 확정 | DailyHeadcountForm | 개별 폼과 달리 AI 제안 없음. 명시적 하루 AI 참고값 불러오기 추가. GET은 입력란만 채우며 DB 변경 없음 |
| 최종 식수→재료량 | Recipe.required_amount × final_headcount | AI100명·최종80명에서 .1kg/인→8kg. AI값을 최종값으로 강제 대입하지 않음 |
| 같은 이름 재료 합산 | 기존은 ingredient.name | kg와 개가 합쳐지는 결함 재현. PK 기준 계산, 이름 중복 시 단위/ID 표시 |
| 부족량→발주 입력 | 기존 name/amount 전달 | 동명 품목 여러 행에 같은 수량이 채워질 위험. ingredient_ids 전송 및 ID 우선 채우기. 잘못된/중복 ID·수량400 |
| 발주예정서→업체 주문→검수 입고 | 기존 품목 FK/명시 규격/합격량 | 기존 전체 회귀로 검증 유지. 예측·발주만으로 입고하지 않음 |
| 최종 식수→재고 차감 | 명시적 사용 확정 POST | 미확정 차단, 중복 차감 방지, FIFO 유지 |
| 재고 차감→선택일 수불 | InventoryLog.transaction_date | 급식일 대신 실행 당일 기록 결함. 신규 출고는 선택 급식일+처리 시각의 로컬 시간으로 기록. 설명에 실제 실행 ISO 시각 별도 보존 |
| 차감 후 조회 | 기존은 월간 식단/현재 날짜로 이동 | 성공·실패·중복 요청 시 선택 날짜·끼니를 유지하도록 수정 |
| 주간 수불 | 실제 InventoryLog 합산 | 예측·확정만으로 기록이 생기지 않는 것이 정상. 현재 lot 잔량과 과거 기말 기준의 차이도 화면에 설명 |
| 조리지시서·예측 보고서 | 최종 기준 총량 / 실제 식수 별도 | 기존 회귀 유지. AI 모델·수동값·확정값·실측값의 의미를 바꾸지 않음 |

## 재현과 회귀

신규 `integration_tests/test_headcount_handoffs.py` 10개.

1. 명시적 AI 제안 불러오기:100명이 두 입력란에 제안되고 원래 headcount0/final NULL/재고 로그는 불변.
2. 이미 확정한0명은 AI 제안100명으로 덮어쓰지 않음.
3. AI 예측만 있고 미확정이면 출고/사용 완료 생성 없음.
4. AI100 / 수동90 / 최종80에서 필요량·출고8kg, AI예측100 유지.
5. 과거 급식일 거래 날짜 및 당일 수불 기초20·사용8·기말12.
6. 성공·재시도 때 날짜/끼니 유지, 출고1건.
7. 동명 감자 kg와 개를 별도 ID로 유지:8kg/80개.
8. 산출→발주 폼 ID 전달 및 해당 ID 수량만 설정.
9. 오늘의 입고로 과거 식사를 소급 차감하지 못하도록 FIFO 거부·원자적 롤백.
10. 수량 길이 불일치·중복 ID·NaN 주문 입력 거부.

수정 전 신규8개 중3통과·5실패를 확인했다(`before.log`, 응답 HTML/격리 CSRF 출력 제거). 보호 경계2개 추가 후 신규10개를 전체500개 회귀에 포함했다.

급식일 기준 출고로 고친 뒤 기존 역사 날짜 E2E3개가 실패했다. 원인은 테스트가 10월 식사를 대상으로 하면서 입고는 실제 실행일(11월)에 생성했기 때문이다. 검사 합격량·출고량·FIFO assertion을 유지하고 테스트 입고 시각을 해당 급식일 이전으로 바로잡았다(`test_requirements.py` 2개, `test_workflows.py` 1개). 미래 입고를 과거에 쓸 수 있도록 FIFO를 완화하지 않았다. 추가 반대 시나리오가 명시적으로 차단을 검증한다.

## 변경 파일

- `procurement/workflow_forms.py`, `procurement/workflow_views.py`, `templates/workflow/headcounts.html`: 일괄 AI 제안.
- `templates/forecasting/predict_result.html`: 확정 단계 연결 및 예측/실제 재고 의미 설명.
- `forecasting/services/ingredient_calc.py`: 식재료 ID별 합산. 유일 이름의 기존 dict key 유지, 동명 key만 단위/ID로 구분. 새 ingredient_id 제공.
- `procurement/views.py`, `templates/procurement/order_create.html`, `templates/forecasting/required_ingredient_list.html`: ID 기반 부족량 전달과 기존 이름 경로의 동명 자동 채우기 방지.
- `meals/release_patch_views.py`, `templates/meals/deduct_inventory_preview.html`: 급식일 출고, 처리 시각 설명, 필터 유지 및 식수·수불 이동 링크.0명 차감용 입력 허용.
- `templates/workflow/ledger.html`: 실제 수불 및 현재 lot 기준 설명.
- 위 신규 테스트 및 기존 역사 시나리오3개의 테스트 준비 시간 보정.

새 모델/migration 없음. AI 모델 파일·학습·추론 입력/알고리즘은 변경하지 않았다. 변경한 ingredient_calc는 소요량 계산 서비스다. 기존 미커밋 변경이 있는 파일은 그 내용을 보존하며 필요한 부분만 확장했다.

## 검증 및 증거

`verification/headcount-flow-audit-20261119/`:

- Django check / makemigrations --check --dry-run: 성공, migration 변경 없음.
- SQLite 최종500개:490통과·10skip·실패0 (`sqlite-final.log`).
- MariaDB 최종500개:497통과·3skip·실패0 (`mariadb-final.log`).
- JavaScript16개 통과 (`javascript.log`).
- 브라우저 결과와 후속 실제 데이터 검사는 아래 최종 증거를 따른다. 실제 사용자의 인수 테스트가 아니다.
- `preview-readonly-summary.json`: 실제 Preview 읽기 전용 개수. 로그 원문/비밀번호/토큰 없음.

전체 회귀의 기존 실제 AI 모델 smoke/E2E가 포함되나 새 예측 정확도나 현업 수용을 검증했다고 주장하지 않는다. SQLite의10skip은 락·경합 등 해당 환경 미지원 기존 시나리오이며 MariaDB3skip은 SQLite 전용 전시 seed 검사다. DB별 재실행과 브라우저 체크포인트를 합산하지 않는다.

주요 실행 형태: 새 작업 전용 네트워크/tmpfs MariaDB·Redis에서 소스를 읽기 전용 마운트해 `manage.py check`, `makemigrations --check --dry-run`, `manage.py test`를 config.test_settings/config.auth_mysql_test_settings로 각각 실행. 공개 Preview에는 GET/SELECT만 실행했다.

## 남은 문제와 다음 조치

1. **Preview 배포 필요**: 이번 요청은 조사·격리 수정이다. 기존 Preview는 이전 배포 이미지이며 이 수정은 아직 공개되지 않았다.
2. **기존2건 데이터 보정은 별도 승인 필요**: 날짜만 임의 수정하면 해당 기간의 기초/기말과 FIFO 해석이 바뀐다. 백업 후 원본·변경 전후 수불·입고 선후 관계 검증 및 감사 기록을 갖춘 보정 절차로 진행해야 한다. 이번에 SQL UPDATE하지 않았다.
3. 제보한 실제 계정/날짜/끼니별 재현 자료가 추가되면 해당 화면과 경로를 대조할 수 있다. 이번90건 중13건 미확정은 확인된 상태이지 자동 수정 대상이 아니다.
4. is_confirmed와 final_headcount의 관계: 발주/재고는 final 존재를, 조리지시서는 두 조건을 사용한다. 실제 불일치0건. 수동 DB/가져오기와 장기적 스키마 계약을 명확히 해야 하며 이번에 일괄 상태 변경하지 않았다.
5. 과거 기간의 lot 잔량 이력/대사는 별도 과제다. 현재 lot 잔량을 과거 기말값처럼 안내하지 않도록 했다.
6. 전 업무에 대한 현업 인수 완료는 아니다. 부분 납품/반품·회계 정책 등 기존 미완료 범위는 이전 보고서 제한을 유지한다.

## 최종 브라우저·데이터 확인

Chromium8개 검증 지점 통과, pageerror0. 실제 화면에서100명 제안을 불러온 뒤80명으로 수정·확정하고, 동명 품목 소요량 분리와 ID 발주 입력 전달, 과거 급식일 사용 확정 및 그 날짜 수불까지 수행했다. 최종 DB 조회에서 예측100/직접 예상100/확정80/사용 완료, 재고12kg·120개, 출고 거래일2026-11-09를 재확인했다(`browser.json`, `browser-data-check.json`). 브라우저의100명은 합성 예측 레코드이며 모델 추론 검증으로 세지 않는다.

초기 브라우저 검사1회는 셀을 연결한 textContent 문자열에서 숫자 경계를 판정해 실패했다. 실제 td 값 조회로20/0/8/0/0/12와200/0/80/0/0/120이 맞음을 확인했다. 이후 새로운 격리 스키마에서 td별 비교로 전체 흐름을 재실행해 통과했다. 기대 수량이나 제품 요구사항을 낮추지 않았다.

기존 공개 Preview5개 healthy 상태를 확인했다. 작업 전용 브라우저2개·MariaDB·Redis·네트워크와 일시 비밀번호/env만 정리하며 원래 서비스·DB/볼륨은 그대로 둔다. 커밋/push/배포 없음.
