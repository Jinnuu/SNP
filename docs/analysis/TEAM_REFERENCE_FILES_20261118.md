# 팀원 제공 파일 검토 — 2026-11-18

## 범위와 보호

`feature/ui-redesign-three-modes`의 기존 미커밋 작업을 보존했다. `temp/` 입력 파일은 수정하지 않았다. 실제 DB의 `loaddata`, 계정 변경, 운영 서비스 변경, Preview 배포, push는 실행하지 않았다.

## 파일별 확인 결과

| 파일 | 확인한 내용 | 현재 판단 |
|---|---|---|
| foodsense_shared_data.json | UTF-16 Django fixture. 메뉴1065, 레시피3538, 식단152, 식단메뉴748, 업체7, 발주203, 발주항목1915, 발주계획2, 계획항목212, 식수예측15, 참석예측30건 | 기존 PK 충돌·누락된 외래키 검증 없이 기존 DB에 적용 금지. 구조만 조사했으며 실제 적재 호환성 미검증 |
| 레시피(2018.03.05~03.11).xls | 실제 BIFF XLS. `레시피`141행10열, `레시피 (2)`181행10열. 일자/구분/메뉴/재료/예상식수/1인량/총량/비고 형태 | CSV 예시가 아니다. 재료 한 셀에 여러 품목, 수량·단위가 비어 있는 행이 있다. 이를 임의의 1인량으로 등록하면 안 됨. 신규 형식 업로드는 미구현 |
| 식단표 11.16~11.22.hwp | HWP5 본문 추출 성공. 제목2026.11.16~11.22, 7개 날짜와 조식·중식·석식 및 메뉴 확인 | 현재 CSV/XLSX 업로더로 직접 처리 불가. 본문 텍스트 순서만으로 날짜별 표 셀 매핑을 확정하지 않음. HWP/HWPX 업로드는 미구현 |
| (2015.2.24~3.1) 조리지시서.xlsx | 화·수·목·금·토·일·Sheet2·Sheet3 총8시트. 앞6개 업무 시트, 뒤2개 빈 시트. 날짜/예상식수/메뉴/재료/총량/비고 6개 주요 열. 첫 업무 시트42행7열, 다른 업무 시트39행7열. 세로 인쇄, 인쇄영역 미지정. 첫 시트 제목 A1:G1 병합 | 현재 `meals/cooking_export.py`의 주요6열과 동일. 샘플 제목은 입고분 날짜이고 시스템은 조리 날짜·끼니 기준이므로 그대로 치환하지 않음. 수량·재고사용 문구는 예시이며 코드에 고정하지 않음 |

### 확정할 수 없는 부분

- HWP 끝부분에 `04.29(월)조식` 문구가 별도로 있다. 이를 11월 식단으로 자동 해석하거나 날짜를 수정하지 않았다. 셀 좌표 기반 미리보기 및 사용자 확인 필요.
- XLS에는 일부 자유문구의 괄호 숫자가 있으나 단위와 1인량의 의미가 확정되지 않는다. 자유문구에서 임의 수량을 추출하지 않았다.
- JSON은 inventory 모델 레코드를 포함하지 않는다. 레시피·발주가 참조하는 식재료의 동일 PK가 대상 DB에서 동일 품목인지 검증해야 한다. 실제 fixture 적재 성공을 주장하지 않는다.
- 샘플 조리지시서의 `7통` 등은 해당 제품의 명시적 규격 없이 kg으로 역산하지 않는다.

## 이번 코드 수정

`templates/procurement/order_detail.html`에서 `현재 배송 상태` 문구와 상태 배지를 제거했다. 상태 필드, 서버 상태 전이, 발주 승인·배송 처리 버튼은 보존했다. 요청을 명세서 표시 제거로 해석했으며 업무 상태 관리 자체를 삭제하지 않았다.

`integration_tests/test_colleague_feedback.py`의 기존 발주 상세 회귀 테스트에 상태 문구 부재 및 발주 승인 버튼 보존 assertion을 추가했다.

## 실행 검증

운영 DB에 연결하지 않는 `--network none`, 소스 읽기전용 마운트, `/tmp` tmpfs Docker 환경에서 실행:

```sh
docker run --rm --network none --read-only --tmpfs /tmp \
  -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/workspace:ro" -w /workspace \
  --entrypoint python snp-ui-preview-web:feedback-20261117 \
  manage.py test integration_tests.test_colleague_feedback.ColleagueFeedbackTests.test_order_footer_matches_all_eight_columns \
  --settings=config.test_settings --verbosity=1
```

결과: 1개 통과, 실패0. Django system check 오류0. 전체 회귀·MariaDB·브라우저 검증은 이번 작업에서 미실행. Preview는 재빌드/배포하지 않았으므로 공개 화면에 이번 상태 배지 제거가 아직 반영되지 않았다.

## 후속 구현 순서

1. 공유 fixture를 격리 DB에서 누락 모델·외래키·PK 의미까지 검사하고 데이터 공유 방법 결정.
2. HWP/HWPX 표 셀과 날짜를 보존하는 공통 파서 및 저장 전 미리보기 설계. 확정/사용 완료 식단 보호와 원자적 저장 유지.
3. 레시피 XLS에서 수량이 없는 항목을 오류/미완성으로 안내하는 가져오기 정책 확정. 기존 CSV 변경은 별도 실제 CSV 예시 필요.
4. 조리지시서는 입고일 기준 제목과 조리일 기준 제목의 업무 차이 확인 후 출력 범위 결정.

## 후속 구현·배포

위 내용은 최초 조사 당시 상태다. 이후 사용자 지시로 HWP/HWPX 미리보기·확인 저장, CSV 레시피 및 구형 XLS 변환을 구현하고 Preview 배포까지 마쳤다. JSON 적재는 사용자 지시로 제외했다. 최종 결과와 실제 스키마 충돌 예시는 [반영 보고서](TEAM_FEEDBACK_IMPLEMENTATION_20261118.md)를 참조한다.
