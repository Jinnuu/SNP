# 업무 화면·전문가 예상값 피드백 반영 — 2026-11-20

기준: feature/ui-redesign-three-modes / HEAD da41711 + 기존 미커밋 변경. 기존 변경 보존, 안정 브랜치·원본 checkout·다른 서비스 변경 없음.

## 요구별 상태

| 요청 | 상태 | 실제 반영 / 한계 |
|---|---|---|
| 검수한 품목 뒤로 | 완료 | 미검수 우선, 검수한 품목 뒤. 같은 발주 내부도 정렬. 목록 일괄 검수 유지 |
| 일간 식단 없애기 | 완료(UI) | 내비게이션/등록 탭에서 제거. 옛 URL·POST·공통 날짜 편집은 호환성 유지 |
| 주간은 일주일 단위 | 완료 | 월~일 정확히7일, 월경계 포함, 이전/다음 주·주간 날짜 조회. 다음 월요일은 다음 주 화면에서 편집 |
| 공식 파일 준비 | 완료(XLSX/CSV) | 식단·레시피 빈 v1 양식. 업로드 화면 다운로드. 작성 안내 별도 시트, 예시 자동 등록 없음 |
| 스마트 발주에 식수 업무 통합 | 부분 완료 | 포함된 날짜별 영양사 예상/AI 참고/최종 입력과 예상 저장·최종 확정을 같은 화면에 추가. 자동 추론은 미구현 |
| 발주 기간에 따라 자동 예측 | 미구현 | 현재 날짜별 수동 예측·재예측 유지. 날짜 범위가 곧 자동 추론 완료를 의미하지 않음 |
| 식단 저장 후 백그라운드 예측 | 미구현 | 별도 작업 큐/상태/실패 재시도/다중 요청 보호가 필요. 완료로 표시하지 않음 |
| 영양사 예상 입력 | 완료(저장/비교) | AI와 별도 입력. 예상 저장만으로 최종 확정하지 않음. 최종0명 지원. 모델 특성 연결은 별개 |
| 거래처 목록 개선 | 완료(UI) | 실제 회사명/분류 정렬, 발주 연결 업체 수, 실제 누적 발주 건수·최근 거래일. 가짜 업체/매출/연락처 추가하지 않음 |
| 수불 기간 내 거래·발주 품목 | 완료 | 기간 내 재고 거래 또는 주문 생성일 기준 신규 발주 품목이 기본. 입고/폐기/조정도 누락하지 않음 |
| 조정0 숨기기 | 완료 | 조회 결과 전체 조정0이면 조정 열 숨김. 다른 행에 조정이 있으면0인 셀은 대시. 조정0이라는 이유로 유효한 입고/출고 행을 삭제하지 않음 |
| 수불 검색·필터·최근순 | 완료 | 품목/규격/업체 검색, 분류, 활동/기말재고/전체 범위,0포함,최근/이름/분류 정렬 |
| 11~12월 max 임의 값 | 완료(시연 자료) | 61일×3식=183개 합성 영양사 예상. 파일과 Preview 제안 표시. 실제 관측값이나 AI 결과를 생성하지 않음 |

## 합성 max의 의미와 제한

파일: docs/demo_data/synthetic_expert_max_2026_11_12.csv.
열: date,breakfast_max,lunch_max,dinner_max,source.
기간: 2026-11-01~12-31. source=synthetic_expert_demo_not_observed.

조식180·중식320·석식260을 중심으로 날짜별 ±6명, 주말20/40/30명 감소의 교육용 규칙이다. 실제 시설 기준/현업 입력/실측이 아니다.

Preview에서 기존 예상0·미사용·최종0명이 아닌 식사에 합성 제안을 표시한다. **GET은 저장하지 않으며 명확히 ‘전시용 합성 제안·저장 전 미반영’으로 표시한다.** 기존 예상이0보다 크면 유지하고, 이미 최종0인 식사에는 제안하지 않는다. 사용자가 저장할 때만 기존 save_headcount로 반영한다. 예상 변경 시 기존 최종 확인/발주 재검토 정책은 유지한다.

현재 웹 prediction_service.py는 모델 입력에서 *_max를 제외하고 DataProcessor.append_prediction_row도 DB의 headcount를 읽지 않는다. 따라서 이 파일을 준비했다고 전문가 max가 AI 결과에 반영된 것은 아니다. 원본 data/new_data.csv를 이 파일로 교체하면 안 된다. 실제 식수 열과 이력이 없는 별도 제안 파일이다.

원본 CSV·모델·추론 방식은 보존했다. max를 모델에 쓰려면 학습 특성/목표의 의미를 검증해야 하며, 임의 컬럼 추가로 호환성을 맞췄다고 주장하지 않는다. 기존 모델 결과와 독립적인 전문가 예상 비교/최종 결정은 현재 가능하다.

## 코드

- procurement/workflow_views.py: 검수 평탄화 정렬, 수불 집계/필터, smart_headcounts 저장·확정.
- procurement/workflow_forms.py: SmartHeadcountForm 정수/상한/최종값 검증.
- procurement/views.py, templates/procurement/order_from_mealplan.html: 영양사/AI/최종 통합 입력.
- meals/views.py, templates/meals/mealplan_list.html: 정확한7일 주간 조회·월경계·주별 탐색.
- templates/meals/_planning_tabs.html, templates/partials/top_nav.html, mealplan_bulk_upload.html: 일간 진입점 제거/공식 양식 연결.
- meals/template_views.py, meals/urls.py: 빈 식단/레시피 XLSX/CSV 다운로드.
- forecasting/expert_demo.py, forecasting/urls.py: 합성 제안 생성과 다운로드. 실제 모델 출력과 별개.
- procurement/supplier_views.py, templates/procurement/supplier_list.html: 실제 거래 현황.
- templates/workflow/ledger.html, inspections.html: 필터/표/정렬.
- integration_tests/test_late_feedback.py: 신규8개 회귀.
- 기존 ledger 기초재고 검증은 scope=all을 명시하여 같은 계산 기대값 유지.
- 기존 주간 ‘8번째 다음 월요일’ UI 테스트는 이번7일 요구에 맞춰7일+다음 주 탐색으로 변경. 기존 URL·메뉴 검색·수정은 유지.
- 신규 migration 없음.

## 실제 테스트

- Django check 통과, makemigrations --check --dry-run 변경 없음.
- SQLite540개:530 pass/10 skip,실패·오류0.
- MariaDB540개:537 pass/3 skip,실패·오류0.
- 기존 모델 로드·오프라인 추론 smoke도 전체 회귀에서 실행. max 연계 검증을 뜻하지 않는다.
- 격리 Chromium8지점: 로그인,주간7일/월경계/일간 메뉴 제거,공식4형식 다운로드,검수순서,수불필터,스마트 전문가120/최종80 저장·재조회,거래처 이력,모바일.
- 격리 DB: 전문가120/최종80 별도 저장. 예측 결과를 생성/조작하지 않음.
- 공개 Chromium6지점: 주간7일·일간 메뉴 제거,공식/합성 CSV 다운로드,스마트 입력 표시,수불필터,검수순서,거래처 이력. 업무 저장 및 추론 미실행.
- 초기 회귀의 옛8일 주간 표시 기대1건 실패는 사용자 변경 요구와 충돌하여 새7일/다음 주 탐색 기준으로 수정한 뒤 전체 재검증했다.
- 브라우저 최초 복원 DB의 시연 날짜가 기존 계획과 겹쳐 seed 실패. 실제 DB는 건드리지 않고 별도 새 격리 DB로 옮겨 성공했다.
- JS 단위 스위트는 별도 재실행하지 않았다. 신규 동선은 Chromium으로 검증했다.

증거: verification/workflow-polish-deploy-20261120/의 sqlite-full.log,mariadb-full.log,browser.json,browser-db-proof.json,public.json,screenshots/.

## 자동 예측 후속 작업

완료로 간주하지 않는다. 다음 단위로 진행해야 한다.
1. 현재 웹 모델과 연구 모델의 입력/목표 계약, *_max 의미 확인. 필요 시 모델 교체/학습은 별도 범위.
2. 기존 수동 추론 인터페이스를 재사용하는 영속 작업 큐/별도 worker, 날짜+끼니 중복 방지·재시도·작업 상태.
3. 식단 저장 트랜잭션이 끝난 뒤 enqueue. 예측 실패해도 식단 저장과 수동 식수 업무 유지.
4. 주문일 범위에 실제 포함되는 급식일(금요일/주말/월요일 포함)을 기준으로 요청. 단순 GET이 업무 값을 변경하지 않도록 CSRF 보호된 작업 요청.
5. 기존 예측은 자동 덮어쓰지 않고, 명시적 재예측만 기존 이력·버전 보호 경로 사용.
6. 결과가 나와도 영양사 입력/최종 인원/이미 발행한 주문·재고는 자동 변경하지 않음.
7. 입력 중인 폼을 새로고침하지 않고 AI 참고 셀만 갱신. 역할·동시성·실패 복구·실제 모델 추론으로 검증.

## 적용

Preview 전용 백업·격리 복원 및 원본 테이블 fingerprint 일치 확인 후 web/recovery-mail/proxy만 반영했다. DB/cache 재시작·데이터 migration 없음. 원격 push·안정 브랜치 변경 없음. 보호·정리 결과는 preservation.json/cleanup.json을 참고한다.

배포 도중 실제 사용자가 발주예정서1건과 상세25행을 새로 만들었다. 신규 자료를 삭제/롤백하지 않았다. 해당 신규 자료를 제외한 기존 업무 행의 지문은 일치했다(live-concurrency.json). 모델 파일과 원본 모델CSV는 이전 배포 이미지와 바이트 단위로 같고 추론 코드도 변경하지 않았다. Preview5개 healthy, 보호 대상 서비스·기존 비밀 파일 동일, 격리 자원 정리 완료.
