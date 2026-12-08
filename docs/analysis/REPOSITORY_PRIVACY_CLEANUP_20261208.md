# 공개 저장소 및 브랜치 정리 — 2026-12-08

## 범위

사용자 요청에 따라 공개 저장소 `Jinnuu/SNP`의 최신 파일에서 식별 가능한 계정 표기를 익명화하고 작업 브랜치를 정리한다. 공개 상태와 기존 이력은 유지한다. 실제 계정·비밀번호·권한·DB·서비스는 변경하지 않는다.

## 공개 파일

- 문서의 실제 개인 계정명을 예시 식별자로 치환했다. 운영 관리자·시범 로그인 계정 표기는 문서에서 예시로 변경했다. 예시 이름은 실제 로그인 가능한 자격증명이 아니다.
- 개인 계정명이 직접 포함된 과거 검증 스크립트도 예시 식별자로 치환했다. 당시 실행 사실은 문서로 남긴다. 변경된 예시 스크립트는 실제 계정으로 실행한 원본과 동일한 입력이라고 주장하지 않는다.
- 원시 verification JSON·로그·화면·다운로드 산출물은 계정 정보 포함 가능성이 있어 공개 최신 트리에서 제외했다. 검증 스크립트·README와 익명화된 최종 회귀 요약 `verification/release-20261208/results.json`은 보존했다.
- 기존 발표·UI 화면 캡처 및 관련 출력물도 사용자 이름 노출 여부를 모두 확인하지 못했으므로 최신 트리에서 제외하고 로컬 원본을 보존했다. 재공개 시 별도 개인정보 검토가 필요하다. 과거 문서의 해당 산출물 링크는 로컬 보존 자료를 가리키며 현재 공개 파일이 아니다.
- 이미 제외한 계정 덤프·비밀 설정·로컬 참고 문서는 계속 제외한다. 실제 비밀번호 값을 문서에 대체로 적거나 공개하지 않는다.
- 현재 알려진 개인 계정 식별자 및 로컬 시범 비밀값과 추적 텍스트 파일의 일치 여부를 검사했다. 일반적인 `admin` 명칭, 역할 정의, 격리 테스트의 가상 계정은 인증 비밀 자체가 아니므로 앱 코드를 임의 변경하지 않는다.

## 브랜치 정책

`main`에 완전히 포함된 feature/feat/fix/temp 작업 브랜치와 병합 완료된 prototype/kanghun만 삭제 대상으로 선정했다. 미병합 6개와 develop·Sprint 기준 브랜치·main은 유지한다. 로컬 브랜치는 삭제하지 않는다.

삭제 전 전체 ref 목록과 검증된 Git bundle을 비공개 로컬 `.ui-preview/repository-cleanup-20261208/`에 보존했다. bundle에는 민감한 과거 이력도 포함될 수 있으므로 공개 업로드하면 안 된다. 복구는 해당 bundle에서 필요한 ref를 fetch하고 해당 브랜치만 push하는 방식으로 가능하다.

## 중요한 한계

**최신 파일 정리는 과거 커밋의 민감정보를 지우지 않는다.** 사용자는 공개 유지 및 현재 파일 정리를 선택했으며 과거 이력 재작성은 이번 범위가 아니다. 삭제된 브랜치의 커밋도 main의 조상이거나 다른 ref·복제본에 남을 수 있다. 이미 노출된 비밀번호의 안전성은 단순 마스킹으로 회복되지 않는다. 해당 계정의 소유자가 별도 비밀번호 변경·재사용 여부를 확인해야 한다. 이번 작업은 실제 비밀번호를 변경하지 않는다.

## 검증

제품 Python·Template·JS·모델 및 DB migration은 수정하지 않는다. 따라서 전체 회귀를 반복하지 않고, 수정한 검증 스크립트의 구문과 diff 및 최종 공개 텍스트를 검사한다. 12월 8일 앞선 코드 반영의 전체 회귀 결과는 `MAIN_PUBLICATION_20261208.md`에 기록되어 있다. 이 정리가 새 전체 회귀 실행이나 사용자 인수 검증을 의미하지 않는다.

## 병합 완료 삭제 대상 23개

- `feat/Kanghoon-procurement`
- `feat/Kanghoon-procurement-system-upgrade-modify`
- `feat/Myoung-ingredient-calc`
- `feat/Myoung/procurementfunc`
- `feat/deficiency_calc`
- `feat/forecasting-ui-ux`
- `feat/ingredient-regi-combobox`
- `feat/ingredient-regi-file`
- `feat/kanghoon/comprehensive-improvement`
- `feat/kanghoon/comprehensive-improvement2`
- `feat/kanghoon/recipe_list`
- `feat/meal-and-order-management`
- `feat/procurement-system-upgrades`
- `feat/sprint4-new-design`
- `feature/sprint7_docs-completion`
- `feature/ui-redesign-three-modes`
- `fix/inventory-UI`
- `kanghun`
- `prototype`
- `temp/sprint7-docker`
- `temp/sprint7-integration`
- `temp/sprint7-integration-temp`
- `temp/sprint7-ui-v1`

## 미병합 보존 대상

- `feat/Myoung/recipe-file`
- `feat/sprint7-ux-inventory-flow`
- `feat/sprint7-xlsxupload`
- `feat/ui-system-redesign`
- `sprint4-for-merge`
- `temp/sprint6-docker`

## 후속 feat 브랜치 정리

사용자가 스프린트별 feat 작업 브랜치의 추가 정리를 요청했다. 아래 4개는 2026년 4~6월 작업이며, main에 직접 포함되지 않은 커밋이 각각 1/1/1/4개 있다. 동등 기능의 완전 반영을 새로 검증했다고 주장하지 않는다. 원격 목록 정리를 위해 삭제하고, 각 tip이 기존 검증된 전체 bundle에 동일하게 포함됨을 확인했다. 별도 로컬 `refs/archive/20261208/feat/...`에도 끝점을 보존했다. 미반영 변경이 필요하면 백업에서 복원할 수 있다.

- `feat/Myoung/recipe-file`: `fddcee21fc1a`
- `feat/sprint7-ux-inventory-flow`: `2bd8d0e46836`
- `feat/sprint7-xlsxupload`: `f5de5a3f7282`
- `feat/ui-system-redesign`: `f924836e4fac`

앞의 미병합 보존 목록은 최초 조사 시점의 기록이다. 후속 정리 후에는 `sprint4-for-merge`, `temp/sprint6-docker`와 Sprint 기준·develop·main만 원격에 남긴다. 이 작업도 과거 민감정보의 이력 삭제를 수행하지 않는다.
