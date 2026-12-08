# 테스트와 검증

## 최신 자동화 결과

**실행일: 2026-12-08.** 서비스 DB와 분리된 Docker 시험 환경에서 전체 suite를 재실행했습니다.

| 환경·검사 | 전체 | 통과 | 건너뜀 | 실패 |
|---|---:|---:|---:|---:|
| Django · SQLite | 580 | 569 | 11 | 0 |
| Django · 격리 MariaDB | 580 | 577 | 3 | 0 |
| JavaScript · Node | 16 | 16 | 0 | 0 |

Django check, migration drift, TypeScript 검사도 통과했습니다. 후보 이미지의 runtime 파일과 시험 대상 코드, 기존 모델·입력 파일의 동일성도 확인했습니다. SQLite와 MariaDB는 같은 suite를 다른 DB에서 실행한 결과이므로 독립 기능 1,160개로 더하지 않습니다. 건너뛴 항목은 통과 수에 포함하지 않습니다.

기계 판독 요약: [`verification/release-20261208/results.json`](../verification/release-20261208/results.json). 여기에 적힌 당시 커밋 식별자는 이력 정리 이전 값일 수 있습니다. 이력 정리는 제품 코드의 동작을 바꾸는 작업과 구별합니다.

## 제출 시험 결과와의 관계

제출 D07은 시스템 사례 **36개 중 29개 통과, 7개 미실시**를 기록합니다. 사용자 스토리 추적은 해당 문서 정의에서 **34/44**이며, 이를 제품 전체 완성도나 사용자 만족도로 일반화하지 않습니다.

D08의 자동화 수치인 SQLite 462통과·10skip / MariaDB 469통과·3skip는 당시 472개 suite의 기록입니다. 위의 580개는 이후 추가된 회귀까지 포함해 다시 실행한 결과입니다. 제출본 사례 수, 테스트 함수 수, 브라우저 클릭 단계 수는 서로 다른 단위입니다.

## 레벨별 해석

| 레벨 | 예 | 근거와 한계 |
|---|---|---|
| 단위 | 단위 환산, 수량·금액 계산 | 독립 함수의 입력과 산출값 검증 |
| 통합 | View·ORM·DB, 검수→입고, 재예측 이력 | Django TestCase여도 검증 범위가 여러 구성요소면 통합 |
| 시스템 | 로그인부터 발주·검수·출고·문서까지 | 제출 D07의 개발자 브라우저 시나리오와 별도 비교 |
| 인수 | 현업 영양사·업체가 업무와 복구를 직접 수행 | 실제 사용자 인수 완료 근거 없음 |

이번 문서 개편에서 제품 테스트 580개를 다시 실행한 것은 아닙니다. 같은 날 앞선 코드 반영 시 수행한 결과를 재사용하고, 문서 링크·코드 경로·출처 추적을 별도로 검사합니다.

## 회귀 코드

| 영역 | 대표 파일 |
|---|---|
| 모델 추론·재예측·작업 큐 | `integration_tests/test_ai.py`, `test_reprediction.py`, `test_forecast_queue.py` |
| 식수 전달·최종값 보호 | `integration_tests/test_headcount_handoffs.py`, `test_final_only_smart.py` |
| 발주·규격·검수·수불 | `integration_tests/test_requirements.py`, `test_workflows.py`, `test_bulk_inspection.py` |
| 만료 재고와 신규 구매 | `integration_tests/test_expired_procurement_recovery.py` |
| 공급업체 격리·분할 납품 | `integration_tests/test_supplier_portal.py`, `test_deliveries.py` |
| 조직·관리자·계정 복구 | `integration_tests/test_organizations.py`, `test_access_management.py`, `test_account_recovery.py` |
| 업로드·현장 양식·조리 | `integration_tests/test_reference_imports.py`, `test_reference_documents.py`, `test_cooking.py` |
| 브라우저 업무 스크립트 | `integration_tests/browser_workflow.cjs`, `browser_cooking.cjs` |

## 실행 방법

```bash
scripts/run_local_tests.sh .venv/bin/python
npm --prefix frontend test
npm --prefix frontend run check
```

로컬 스크립트는 Docker 임시 Redis를 만들며 기본 포트 16379를 사용합니다. 이미 사용 중이면 `SNP_TEST_REDIS_PORT`로 빈 포트를 지정하세요. 브라우저 스크립트는 별도의 격리 앱·DB·시험 계정을 준비한 뒤 실행해야 합니다.

`config.auth_mysql_test_settings`는 `auth-db` 호스트의 throwaway MariaDB를 대상으로 합니다. 전용 네트워크, `AUTH_TEST_DB_PASSWORD` 비공개 환경값, 임시 Redis를 준비하고 해당 설정에서 check·migration 검사·test를 실행합니다. 운영 DB의 접속 정보를 시험 환경에 넣지 않습니다. 구형 `scripts/verify_integration.sh`는 wheel 디렉터리와 구형 격리 설정을 요구하므로 모든 최신 인증·Redis 테스트를 별도 준비 없이 실행할 수 있는 만능 스크립트로 간주하지 않습니다.

## D07 시스템 사례

아래 판정은 제출본의 실제 실시 표를 따릅니다. 미실시 사례에 관련 단위·통합 테스트가 있더라도 시스템 시험 통과로 바꾸지 않습니다. 실제 사용자명은 재현에 필요하지 않아 제외했습니다.

| ID | 시험 항목 | 기대·관찰 내용 | 제출본 결과 |
|---|---|---|---|
| STC-01 | 로그인·업무 역할 | 세 계정 로그인 성공, Secure/HttpOnly 세션 | 통과 |
| STC-02 | 조직·관리자 가입 승인 | 가입 직후 PENDING | 통과 |
| STC-03 | 가입 권한값 위조 | 서버가 권한 상승을 거부하고 관리자 직책을 자동 부여하지 않음 | 미실시 |
| STC-04 | 식재료 등록·검색·수정 | 수정한 기준정보와 현재고가 다시 표시됨 | 통과 |
| STC-05 | 메뉴·레시피 관리 | 기준량100g과 단위 보존 | 통과 |
| STC-06 | Excel 일괄 반입 | 파일 행이 레시피·식단으로 저장되고 관련 화면에서 재조회. | 통과 |
| STC-07 | 일간·주간 식단 편집 | 저장·재조회 성공 | 통과 |
| STC-08 | 기존 AI 추론·결과 저장 | 기존 모델 추론 결과 저장·조회 | 통과 |
| STC-09 | 예측 실패 후 수동 업무 | 오류 원인 안내·기존값 보존·수동 업무 지속 | 미실시 |
| STC-10 | 수동 예상·최종 식수 구분 | AI 참고값과 별개로 최종351명 저장 | 통과 |
| STC-11 | 일일 확정·0명·변경 보호 | 유효한 요청만 원자적으로 저장하고 잘못된 요청은 전부 보존 | 미실시 |
| STC-12 | 식재료 총량 산출 | 각 재료35.1kg 산출 | 통과 |
| STC-13 | 명시 포장규격·수량 조정 | 최소8캔·12판 | 통과 |
| STC-14 | 업체별 발주·문서 | 업체별 발주 분리 | 통과 |
| STC-15 | 규격·단위 누락 차단 | 오류 안내·무근거 환산 및 확정 차단 | 미실시 |
| STC-16 | 검수 이전 재고 보존 | 재고0 유지 | 통과 |
| STC-17 | 검수 합격량·중복 요청 | 합격량40kg·36kg만 입고 | 통과 |
| STC-18 | FIFO·식단 사용·수불 | FIFO lot 및 사용 기록 연결 | 통과 |
| STC-19 | 수불 문서·기간 조회 | 기초·입고·사용·폐기·잔량을 화면/문서에서 확인 | 통과 |
| STC-20 | 조리지시서 수정·출력 | 저장 내용 및 최종 식수 기반 총량 표시 | 통과 |
| STC-21 | 월간 검토·금액 표시 | 주문·합격분을 구분 | 통과 |
| STC-22 | 공급업체 수주·출고 | 업체가 일정·수량을 기록 | 통과 |
| STC-23 | 반복 분할 납품·검수 | 누적 납품105kg/합격100kg/불합격5kg/잔량0.20개의5kg 포장으로 환산. | 통과 |
| STC-24 | 조직 직원 초대·역할 | 초대가 즉시 권한을 주지 않음 | 통과 |
| STC-25 | 업체 소속·객체 격리 | 자기 발주200, 타 업체404 | 통과 |
| STC-26 | CSRF·저장형 HTML 방어 | CSRF 누락403 | 통과 |
| STC-27 | 주간 예측 보고서 레이아웃 | 열 겹침 없이 전체 표시 | 통과 |
| STC-28 | HWP 식단 미리보기 | 11.16~20의77개 메뉴를 셀 주소로 표시 | 통과 |
| STC-29 | HWPX 확인 저장 | 격리 DB에서 확인 후 식단 생성 | 통과 |
| STC-30 | 레시피 CSV 저장 | 실제 업로드 폼으로 격리 DB 저장·성공 결과 표시. | 통과 |
| STC-31 | 구형 XLS 작성 양식 변환 | 재료별432행 작성 양식 다운로드 | 통과 |
| STC-32 | 재예측·이력·기존값 보호 | 취소 시 값 유지 | 통과 |
| STC-33 | 모바일·고정 UI·가이드 | Civic으로 유지 | 통과 |
| STC-34 | 실제 SMTP 계정 복구 | 실제 SMTP 자격증명 미설정 | 미실시 |
| STC-35 | 실측 식수·정확도 평가 | 미입력은 산출 불가, 실제0명과 구분 | 미실시 |
| STC-36 | 일반 수불 수동 요청 중복 | 동일 거래의 중복 저장 차단 | 미실시 |

## 아직 검증되지 않은 영역

실제 SMTP 수신, 현장 실측 기반 예측 성능, 대규모 부하·장애 복구, 포괄적 보안 평가, 실제 영양사·공급업체 인수는 추가 검증 대상입니다. 권한·CSRF 테스트만으로 전체 보안 검증이 끝났다고 표현하지 않습니다. 원시 시험 로그와 화면은 계정·환경 정보 검토를 위해 로컬 보관합니다.
