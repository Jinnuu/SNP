# 시스템 구조

SNP는 Django 앱 여러 개가 하나의 웹 애플리케이션을 구성하는 구조입니다. 각 앱을 별도 마이크로서비스로 배포한 구조는 아닙니다.

## 실행 구성

```mermaid
flowchart LR
    Browser[웹 브라우저] --> HTTPS[HTTPS 프록시 / Tunnel]
    HTTPS --> Nginx[Nginx]
    Nginx --> Web[Gunicorn · Django]
    Nginx --> Static[정적 파일]
    Web --> DB[(MariaDB)]
    Web --> Models[로컬 저장 모델]
    Web --> Cache[(Redis)]
    Mail[계정 복구 메일 Worker] --> Cache
    Mail --> SMTP[설정된 SMTP]
    Forecast[기간 예측 Worker] --> DB
    Forecast --> Models
```

독립 Preview Compose에는 `web`, `proxy`, `db`, `recovery-cache`, `recovery-mail`, `forecast-worker`가 정의되어 있습니다. Redis는 계정 복구 제한·메일 큐를 지원하고, 기간 예측 작업은 DB의 `ForecastJob`으로 관리합니다. SMTP 프로세스가 있다고 실제 외부 메일이 발송되는 것은 아닙니다.

## 주요 기술

| 영역 | 저장소 기준 |
|---|---|
| 웹 런타임 | Python 3.12 계열, Django 6.0.3 |
| 화면 | Django Template, TypeScript, Vite, Bootstrap 5.3.3 |
| 데이터 | MariaDB 10.6, Django ORM·migration; 빠른 시험은 SQLite |
| 모델 추론 | joblib, scikit-learn 계열 artifact, `forecasting/services/` |
| 파일 | openpyxl, xlrd, olefile, HWPX XML 처리 |
| 실행 | Docker Compose, Gunicorn, Nginx |
| 검증 | Django TestCase·TransactionTestCase, Node 테스트, Chromium/Playwright |

버전의 실제 고정값은 `requirements.txt`, `frontend/package.json`, `deploy/ui-preview/Dockerfile`을 따릅니다. 프론트엔드는 별도 React SPA가 아니며 Django의 URL·세션·CSRF 구조를 유지합니다.

## 앱별 책임

| 앱 | 주요 모델 | 서비스·연결 |
|---|---|---|
| `accounts` | User, Organization, OrganizationMembership, AccessAudit | `rbac.py`, `organizations.py`, `access_service.py` |
| `meals` | Menu, Recipe, DietPlan, DietMenu, CookingInstruction | `change_policy.py`, `cooking.py`, 업로드 View |
| `forecasting` | AttendancePrediction, PredictionRevision, ForecastJob, MealForecast | `forecasting/services/prediction_service.py`, `processor.py`, `job_queue.py` |
| `procurement` | ProcurementPlan, PurchaseOrder, GoodsInspection, SupplierMembership, DeliveryBatch, DeliveryReceipt | `workflow.py`, `portal_services.py`, `deliveries.py` |
| `inventory` | Ingredient, SupplySpecification, InventoryLog, StockLot, StockAllocation | `lot_services.py`, 보고·수불 View |
| `config` | 공통 설정과 URL | `business_access.py`, `preview_settings.py` |

## 식단과 재료의 관계

```mermaid
erDiagram
    DietPlan ||--o{ DietMenu : includes
    Menu ||--o{ DietMenu : selected
    Menu ||--o{ Recipe : has
    Ingredient ||--o{ Recipe : used_in
    Ingredient ||--o{ InventoryLog : records
    InventoryLog ||--o| StockLot : creates
    StockLot ||--o{ StockAllocation : consumed_by
```

레시피는 메뉴별 식재료의 1인분 기준량과 단위를 저장합니다. 식단은 날짜·끼니 조합으로 구분하며 메뉴를 연결합니다. 조리지시서는 식단에 연결된 현장 지시와 비고를 보관합니다.

## 계산과 데이터 보호

1. 필요한 재료량은 **최종 확정 인원 × 1인분 기준량**을 재료별로 합산합니다.
2. 발주 계산에는 유효하게 사용할 수 있는 재고를 반영합니다. 금요일은 주말과 다음 월요일 조·중식까지 묶는 기존 규칙을 적용합니다.
3. 포장 환산은 `SupplySpecification`의 명시적 기준량·단위를 사용합니다. 라벨 문자열만 보고 무게를 추정하지 않습니다.
4. 주문 확정·업체 수락은 입고가 아닙니다. 검수 합격량을 확정할 때 재고 기록을 만듭니다.
5. 재고 사용은 로트 할당과 출고 기록으로 처리합니다. 조리지시서 수정은 자동 출고가 아닙니다.
6. 요청 키·DB 제약·트랜잭션으로 중복 입고와 잘못된 상태 변경을 방지합니다. 행 잠금 검증은 MariaDB에서 수행합니다.

## 식수 예측 경계

`model_loader.py`는 조·중·석식별 저장 artifact를 불러오고 `prediction_service.py`가 입력 구성과 결과 저장을 처리합니다. 명시적 재예측은 같은 레코드를 갱신하고 이전 결과를 `PredictionRevision`에 남깁니다. 추론 실패가 최종 확정 식수나 발주·재고를 덮어쓰지는 않습니다.

제출 D03의 PyCaret·특정 앙상블 설명을 현재 웹의 정확한 모델 명세로 그대로 사용하면 안 됩니다. 현행 서비스는 저장된 artifact와 추론 코드가 기준입니다. 기간 작업은 현재 `menu_text=None`으로 호출하므로 최신 DB 식단이 항상 모델 입력에 반영된다고 설명하지 않습니다. 연구 모델의 성능과 현재 웹 적용 모델의 성능도 구분합니다.

출처: D08 부록, 각 앱 `models.py`, `config/urls.py`, `compose.ui-preview.yml`, `forecasting/services/`.
