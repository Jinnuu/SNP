# 전시 업무 연결 복구 및 기준 데이터 보완 — 2026-11-19

## 기준과 변경 범위

작업 브랜치 feature/ui-redesign-three-modes, 기준 HEAD da41711. 기존 미커밋 변경을 보존했다. 원격 fetch 후 모든 참조에서 관련 Git 이력과 실제 View/Template/서비스를 조사했다. sprint-final, 원본 sprint7, AI 모델/추론을 변경하지 않았으며 원격 push는 하지 않았다.

## 기능 복구와 사용자 동선

| 항목 | 원인/기존 상태 | 수정 |
|---|---|---|
| 식단 기반 스마트 처리 | 식단 사용 차감과 검수 입고 서비스는 존재하지만 ‘입고/사용’은 수동 폼으로만 연결 | /procurement/workflow/transactions/에서 날짜·식사별 필요량·현재고·사용 후 수량 조회, 기존 검수 입고/사용 차감/수불 연결 |
| 선입고 입력 | 식단 필요량과 입력 화면 분리 | 필요량을 입력란에 채우는 버튼. 실제 받은 양·일시 확인 후 별도 저장. 자동 입고하지 않음 |
| 일일 예상 인원 | 일일 폼은 명시적 AI 불러오기 버튼을 눌러야 제안 표시 | 미입력·미확정 식사만 AI 기본 제안. 날짜별 AI 합계/예측 식사 수/저장된 수동 합계/확정 합계·식사 수 표시 |
| 확정 인원 보호 | 기존 직접 입력 및 0명 보호 필요 | 기존 수동값/최종 확정값(0명 포함) 유지. GET 조회는 저장하지 않음 |
| 레시피 입력 | 전체 메뉴 드롭다운, 기존 레시피 자동 조회 부재 | 메뉴 검색→저장된 식재료 ID·양·단위 불러오기, 저장 후 재조회. ?menu_id= 진입 지원 |
| 만료 예정 재고 | 조회기간에 만료될 lot까지 모든 계산 차단 | 현재 이미 만료된 lot 차단 유지. 미래 만료 예정분은 기간 전체 발주 가용재고에서 한 번만 제외하고 경고. 실제 lot/재고 변경 없음 |

관련 Git 이력: 650935a(발주 자동화), 4e92c17(ERP 문서 분리), 170cdb4(대시보드), 1aa6302(중간 발표), 2d3ac0b/9519e5e(튜토리얼 전환). 검색 증거는 git-history.txt.

정확히 ‘식단 기반 스마트 처리’라는 이전 화면은 원격 이력에서 식별하지 못했다. 기존 meals/release_patch_views.py의 차감과 procurement/workflow.py의 검수·재고 서비스를 재사용해 진입점을 보강했다. 모든 과거 기능의 무누락 복구를 보증하지 않는다.

재고 변경 폼/버튼은 inventory.write 보유자에게만 표시한다. 서버 RBAC, FIFO, 중복 차감 방지, 거래일자, 검수 합격량만 입고하는 규칙을 보존했다.

미래 만료분의 기간 전체 보수적 제외는 먼저 쓸 수 있는 재고까지 제외해 발주량이 커질 수 있다. 날짜별 lot 배분 최적화는 후속 과제다.

## 오류별 원인과 데이터 보완

- 미확정 식수: 업로드 날짜의 final_headcount=NULL. 전시 준비 명령은 미사용·미확정 식사 10개만 교육용 인원으로 확정했다. 기존 값/확정0명 유지.
- 공급업체 누락: 26개 식재료 supplier FK를 확인된 회사의 실제 발주용 User로 연결했다. SUPPLIER_ADMIN_USERNAME 로그인 PK와 발주용 업체 User PK는 다르다(이 DB에서는 업체 User3).
- 규격 누락: 질량/부피/개수 단위 거래의 명시적인 전시 규격 38개 추가. 실제 상품의 포장 중량을 자유문자열에서 추정하지 않았다.
- 레시피 누락: 11월20일의 차조밥·돈등뼈감자탕·갈치조림·소시지케첩볶음·어묵볶음·훈제오리볶음밥·김치전·초콜릿맛아이스크림에 교육용 배합 예시 22행 보완. 검증된 시설 레시피/영양·알레르기 자료가 아니다.
- 촬영용 lot 대부분은 11월25일 만료로, ‘이미 만료’와 ‘장기 조회 중 만료 예정’을 구분해야 했다. 유통기한을 연장하거나 삭제하지 않았다.
- 실제로 만료된 QA 두부 시험 lot는 그대로 남겼다. 재고 담당자의 폐기·정정 확인이 필요하다.

## 강훈 공유 JSON 적용

원본 ingredients_master.json / foodsense_shared_data (1).json을 그대로 loaddata하지 않았다. 새로운 import_preview_shared_masters 명령으로 마스터만 선택적으로 가져왔다.

| 결과 | 수량 |
|---|---:|
| 새 식재료 | 1,181 |
| 새 메뉴 | 911 |
| 기존 메뉴 재사용 | 154 |
| 새 레시피 행 | 2,932 |
| 새 레시피 중 단위/양 미확정 | 2,930 |
| 기존 메뉴 레시피 보존(가져오지 않음) | 606 |

새 PK/FK 매핑과 명칭·단위·규격 기반 재사용으로 충돌을 피했다. 기존 메뉴의 배합을 덮어쓰거나 확장하지 않았다. 원본의 3,538개 레시피 중 3,536개는 단위가 NULL이므로 임의 g/kg 환산하지 않았다. 미확정 행은 required_amount=NULL로 등록하고 원본 수치/단위/매핑은 감사 메타데이터에 보존했다. 이 행들은 기준량 보완 전까지 정상 계산에 사용할 수 없다.

원본 식단·AI 예측·발주·검수·재고 이력은 가져오지 않았다. 같은 digest를 재실행하면 중복 반영하지 않는다. 기존 범용 prepare_shared_fixture 준비물을 직접 loaddata하는 대신 이 선택적 경로를 사용했다.

## 전시 데이터와 보존

새 prepare_preview_exhibition 명령은 명시적인 Preview 또는 격리 복원 환경에서만 실행된다. 기본 dry-run은 롤백하며 --apply가 있어야 반영한다. 배치 감사 로그로 재실행을 방지한다.

- 일부 기초 재고 보충 입고 4건. 합성 선입고라고 기록.
- 과거 미입력 실제 인원 54건을 합성 전시 예시로 추가. 기존 실측 입력은 유지.
- 합성 실제 인원은 HTML/Excel에 ‘전시 예시’ 표시하고 AI 오차율에서 제외. 실측 성능 검증으로 사용할 수 없다.
- 계정 전체 필드(비밀번호 포함), 기존 레시피/lot/검수 원본/발주 원본 보존을 실제 적용 트랜잭션 안에서 검증했다.
- 새 레시피/식수로 영향받는 기존 발주예정서는 기존 서비스의 needs_review 정책을 유지한다.
- 실제 입고·검수·사용 이력을 가짜로 실행하지 않았다. 입고/사용 실작업은 격리 브라우저에서만 테스트했다.

## 변경 파일

- procurement/workflow_views.py: 일일 AI 제안·합계, 통합 스마트 재고 화면 연결.
- procurement/workflow.py: 실제 만료와 만료 예정분 구분, 보수적 가용재고 제외/경고.
- templates/workflow/headcounts.html, stock_transaction.html, preview.html: 합계·계산·입력·경고 UI.
- templates/inventory/inventory_log_form.html: 스마트 처리 진입점.
- meals/views.py, templates/meals/recipe_create.html: 검색/기존 배합 불러오기.
- forecasting/services/reporting.py, forecasting/views.py, templates/docs/weekly_forecast_report.html: 합성 실제 인원 구분 및 오차율 제외.
- procurement/preview_data.py 및 management/commands/import_preview_shared_masters.py, prepare_preview_exhibition.py: 감사·재실행 방지 포함 선택 반영/전시 준비.
- integration_tests/test_exhibition_recovery.py: 신규 회귀 8개.
- 이번 작업의 추가 migration 없음. 기존 작업의 meals/0007·0008은 이전 배포에서 이미 적용돼 있었다.

## 실제 테스트

| 검증 | 결과 |
|---|---|
| Django check | 통과 |
| makemigrations --check --dry-run | 변경 없음 |
| 관련 MariaDB 테스트 | 71 통과 |
| SQLite 전체 | 508 실행: 498 통과/10 skip/실패·오류0 |
| MariaDB 전체 | 508 실행: 505 통과/3 skip/실패·오류0 |
| JavaScript | 16 통과 |
| 격리 Chromium | 7 확인 지점, pageerror0 |
| DB 백업 복원 | 전체 테이블 fingerprint 일치 |
| 복원 DB 리허설 | 계정·기존 레시피·lot·검수·발주 수 보존, 반복 실행 no-op |
| 11월19~20일 발주 계산 리허설 | 오류0, 계산48행 |
| 월 전체 발주 계산 | 미완료: 일부 누락 레시피 및 실제 만료 QA lot 차단 유지 |

명령: 격리 컨테이너에서 python manage.py check; python manage.py makemigrations --check --dry-run; python manage.py test --noinput. MariaDB 설정 config.auth_mysql_test_settings, SQLite 설정 config.auth_test_settings. 쓰기 브라우저는 복원한 격리 DB를 사용했다.

브라우저 검증: 일일 AI100 제안→최종80 저장, 메뉴 검색/0.1kg 배합 불러오기→저장→재조회, 스마트 필요량8kg→기존 차감 확정→수불 출고8/잔량12kg. 선입고 버튼은 입력만 채움을 확인했다.

증거: verification/exhibition-recovery-deploy-20261119/의 targeted.log, sqlite-full.log, mariadb-full.log, javascript.log, browser-isolated.json, screenshots/, data-rehearsal.log, data-apply.log, final-backup-restored.json. 초기 스크립트의 경로/재개 변수 오류는 실제 서비스 변경 전에 수정하고 백업을 덮어쓰지 않고 이어 실행했다.

## 적용 및 남은 사항

Preview 전용 web/recovery-mail/proxy 이미지만 갱신했다. 기존 Preview DB/cache는 재시작하지 않았다. 공개 주소 https://ui.jinnuu.site. 백업은 Git 제외 비공개 .ui-preview/backups에 보관. 롤백 이미지 태그 pre-exhibition-recovery-20261119를 보존했다.

남은 사항:
1. 단위 없는 원본 레시피는 작성자에게 단위와 1인분 기준의 의미 확인 필요.
2. 월 전체 업로드 메뉴의 누락 레시피 매핑 필요. 동명·유사명을 임의로 합치지 않았다.
3. 실제 만료 QA lot의 폐기/정정 판단 필요.
4. 전시 배합·규격·실제 인원 예시는 실제 시설 기준 및 실측과 구분해야 한다.
5. Git 검색으로 모든 과거 기능의 보존을 보증하지 않으며, 테스트한 핵심 연결과 미검증 항목을 구분한다.

## 공개 적용 완료 결과

- Preview 5개 컨테이너 healthy. web/recovery-mail/proxy만 교체.
- 공개 Chromium 확인 7지점 통과, pageerror0: HTTPS 로그인, 일일 인원 합계, 레시피 검색/배합 조회, 스마트 입고·사용 화면, 발주 계산, 전시 실제 인원 표시, 모바일 레시피 화면.
- 공개 서비스에서는 업무 저장 버튼을 누르지 않았다. 허용된 전시 준비/마스터 반영은 별도 원자적 명령으로 수행했다.
- 실제 Preview 재조회: 11월 미확정0, 11월19~20일 발주 계산 오류0/48행. 실제 만료 lot1건 보존.
- 기존 계정 전체 필드/기존 레시피/검수/lot/발주(재검토 플래그 제외) 보존을 실제 적용 트랜잭션에서 통과.
- 8000/8007/8010 컨테이너 및 Preview DB/cache의 ID·이미지·시작 시각·마운트·포트 전후 동일. 기존 비밀 파일 해시 동일.
- 공개 증거: browser-public.json, browser-public.log, screenshots/public-*.png, preview-readonly-summary.json, service-preservation.json.
- 별도 격리 브라우저/복원 DB·Redis·네트워크는 소유권 라벨 확인 후 정리. 비공개 DB 백업과 롤백 이미지는 보존.
- 기존의 광범위한 미커밋 작업을 임의로 묶어 커밋하지 않았다. 원격 push/안정 브랜치 변경 없음.

### 월 전체 계산에 남은 구체적 차단 항목

격리 복원 기준 29종류의 차단 메시지. 삭제/무시하지 않고 유지했다.

- 두부구이: 레시피가 없습니다.
- QA 두부: 사용일 이전 만료 lot가 있습니다. 폐기·재고 상태를 먼저 확인하세요.
- 돈육고추장볶음: 레시피가 없습니다.
- 자장밥: 레시피가 없습니다.
- 양파달걀국: 레시피가 없습니다.
- 요구르트: 레시피가 없습니다.
- 치즈핫도그.케첩: 레시피가 없습니다.
- 탕평채: 레시피가 없습니다.
- 파채돈가스: 레시피가 없습니다.
- 옥수수콘샐러드: 레시피가 없습니다.
- 메이플피칸파이: 레시피가 없습니다.
- 씨리얼: 레시피가 없습니다.
- 아욱장국: 레시피가 없습니다.
- 돈육메추리알조림: 레시피가 없습니다.
- 오징어젓갈: 레시피가 없습니다.
- 흑미밥: 레시피가 없습니다.
- 소고기야채불고기: 레시피가 없습니다.
- 깻잎지: 레시피가 없습니다.
- 레드핑크블러썸: 레시피가 없습니다.
- 수랏간고기말이: 레시피가 없습니다.
- 요거타임(포도맛): 레시피가 없습니다.
- 세계음식체험의날(미국): 레시피가 없습니다.
- 수제햄버거: 레시피가 없습니다.
- 감자튀김: 레시피가 없습니다.
- 탄산음료: 레시피가 없습니다.
- 보리밥: 레시피가 없습니다.
- 차돌짬뽕국: 레시피가 없습니다.
- 탕수육: 레시피가 없습니다.
- 시금치고추장무침: 레시피가 없습니다.
