# 공유 fixture 재검증 — 2026-11-18

## 입력과 실행

`docs_grad/temp/ingredients_master.json` 1,181건, `foodsense_shared_data (1).json` 7,887건. 공유 데이터의 괄호 없는 복사본과 괄호 있는 파일은 SHA256이 동일하다. 원본은 수정하지 않았다.

현재 브랜치 `feature/ui-redesign-three-modes`, HEAD `da41711`. 기존 미커밋 변경을 보존했다. `snp-ui-preview-web:three-modes` 이미지에서 소스를 읽기 전용 마운트하고 `--network none --read-only --tmpfs /tmp`로 실행했다. `config.test_settings`의 DB 경로를 컨테이너 내부 임시 SQLite로 지정한 뒤 migration을 적용하고 식재료→공유 데이터 순서로 `call_command('loaddata', ...)`를 실행했다. 실제 Preview DB와 기존 서비스는 변경하지 않았다.

## 실제 결과

1. 두 원본 모두 UTF-16 BOM이 있어 Django loaddata의 UTF-8 읽기에서 UnicodeDecodeError가 발생했다.
2. 컨테이너 /tmp에만 UTF-8 복사본을 만들어 동일 순서로 재시험했다.
3. 식재료 적재 실패: Ingredient PK1의 supplier_id=38에 해당하는 accounts.User가 없다. 식재료 1,181건 모두 사용자 참조를 포함한다.
4. 공유 데이터 적재 실패: Menu PK1의 cooking_notes가 NULL인데 현재 스키마는 NOT NULL이다.
5. 두 파일을 합쳐도 User 레코드는 없다. 참조되는 사용자 ID는 12,13,32~44이며 공급업체 계정과 작성자가 섞여 있다. 발주 supplier는 업체 PK가 아니라 사용자 PK다.

식재료 참조 누락을 보충하는 파일은 확보했지만 원본 두 개를 단순 순차 적재할 수 있는 상태는 아니다. 위 오류는 첫 실패 지점이며 나머지 모든 데이터의 호환성을 검증했다는 뜻이 아니다. MariaDB 적재 및 Preview 데이터와의 충돌 검사는 이번에 실행하지 않았다.

## 다음 단계

- 원본을 보존하고 UTF-8 변환본 사용.
- 공급업체 사용자 ID와 실제 업체의 대응표 확보. 기존 대상 DB의 같은 숫자 ID에 임의 연결하지 않는다.
- 작성자는 승인된 내부 담당자로 별도 매핑할 수 있으나 공급업체 계정 참조를 전부 admin으로 바꿔서는 안 된다.
- cooking_notes의 NULL은 실제 빈 비고인지 확인 후 변환본에서만 빈 문자열로 정규화. 실제 DB의 제약을 완화하지 않는다.
- 모든 PK/FK 재매핑, 기존 업무 데이터 및 조직 소속 검증 후 격리 MariaDB에서 전체 적재 검증 필요.

증거: `verification/shared-fixture-20261118/isolated-load.json`, `isolated-load.stderr`. 테스트를 위해 사용자 계정을 임의 생성하지 않았고 실제 DB에는 적재하지 않았다.
