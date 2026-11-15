import numpy as np
import pandas as pd
from django.db import transaction
from django.utils import timezone

from forecasting.models import AttendancePrediction, PredictionRevision
from .model_loader import load_prediction_artifact
from .processor import DataProcessor


class PredictionConflict(ValueError):
    """The reviewed result changed while inference was running."""


def snapshot(prediction):
    return {'predicted_count': prediction.predicted_count, 'model_name': prediction.model_name,
            'input_features': prediction.input_features, 'revision': prediction.revision,
            'updated_at': prediction.updated_at.isoformat() if prediction.updated_at else None}


@transaction.atomic
def store_prediction(prediction_date, meal_type, predicted_count, model_name, input_features,
                     *, overwrite=False, expected_revision=None, actor=None):
    from accounts.access_service import policy_lock
    policy_lock()
    prediction = AttendancePrediction.objects.select_for_update().filter(
        prediction_date=prediction_date, meal_type=meal_type
    ).order_by('-created_at', '-pk').first()
    if prediction is not None and not overwrite:
        return prediction
    if overwrite and prediction is not None and prediction.revision != expected_revision:
        raise PredictionConflict('다른 요청이 예측값을 변경했습니다. 최신 결과를 확인하고 다시 요청하세요.')
    if overwrite and prediction is None and expected_revision is not None:
        raise PredictionConflict('기존 예측을 찾을 수 없습니다. 조건을 다시 확인하세요.')
    now = timezone.now()
    features = dict(input_features, predicted_at=now.isoformat())
    if prediction is None:
        return AttendancePrediction.objects.create(prediction_date=prediction_date,
            meal_type=meal_type, predicted_count=predicted_count, model_name=model_name,
            input_features=features, updated_at=now)
    before = snapshot(prediction)
    prediction.predicted_count = predicted_count
    prediction.model_name = model_name
    prediction.input_features = features
    prediction.updated_at = now
    prediction.revision += 1
    prediction.save(update_fields=['predicted_count', 'model_name', 'input_features', 'updated_at', 'revision'])
    PredictionRevision.objects.create(prediction=prediction, revision=prediction.revision,
        before=before, after=snapshot(prediction), actor=actor)
    return prediction


def rerun_attendance_prediction(prediction_date, meal_type, menu_text=None, *, expected_revision=None, actor=None):
    previous = AttendancePrediction.objects.current().filter(prediction_date=prediction_date, meal_type=meal_type).first()
    if previous is None:
        if expected_revision is not None:
            raise PredictionConflict('기존 예측이 변경됐습니다. 조건을 다시 확인하세요.')
        return run_attendance_prediction(prediction_date, meal_type, menu_text)
    if expected_revision is None:
        expected_revision = previous.revision
    if previous.revision != expected_revision:
        raise PredictionConflict('다른 요청이 예측값을 변경했습니다. 최신 결과를 확인하세요.')
    return run_attendance_prediction(prediction_date, meal_type, menu_text,
        _overwrite=True, _expected_revision=expected_revision, actor=actor)


def run_attendance_prediction(prediction_date, meal_type, menu_text=None, *,
                              _overwrite=False, _expected_revision=None, actor=None):
    if not _overwrite:
        previous = AttendancePrediction.objects.current().filter(prediction_date=prediction_date, meal_type=meal_type).first()
        if previous is not None:
            return previous
    artifact, model_file_name = load_prediction_artifact(meal_type)

    
    print("=== ARTIFACT CHECK ===")
    print("artifact keys:", list(artifact.keys()))
    print("artifact target:", artifact.get("target"))
    print("artifact feature_columns length:", len(artifact.get("feature_columns", [])))
    print("======================")

    model = artifact["model"]
    saved_kmeans = artifact.get("menu_kmeans")
    feature_columns = artifact.get("feature_columns", [])

    processor = DataProcessor(data_path="new_data.csv")
    processor.append_prediction_row(
        prediction_date=prediction_date,
        meal_type=meal_type,
        menu_text=menu_text,
    )

    # breakfast / lunch 에서는 저장된 KMeans를 사용
    if saved_kmeans is not None:
        processor.menu_clusterers[meal_type] = saved_kmeans

    processed = processor.get_data(meal_type, fit_clusterer=False)

    target_row = processed[processed["date"] == pd.to_datetime(prediction_date)].tail(1)
    if target_row.empty:
        raise ValueError("예측 대상 날짜 행을 찾지 못했습니다.")

    drop_cols = [meal_type, "date"] + [c for c in processed.columns if "_max" in c]
    X_input = target_row.drop(columns=drop_cols, errors="ignore").select_dtypes(include=[np.number])

    # 학습 시 저장된 컬럼 순서에 맞추기
    if feature_columns:
        missing_cols = [col for col in feature_columns if col not in X_input.columns]
        for col in missing_cols:
            X_input[col] = 0

        extra_cols = [col for col in X_input.columns if col not in feature_columns]
        if extra_cols:
            X_input = X_input.drop(columns=extra_cols, errors="ignore")

        X_input = X_input.reindex(columns=feature_columns, fill_value=0)

    print("=== FEATURE CHECK ===")
    print("meal_type:", meal_type)
    print("X_input columns:", X_input.columns.tolist())
    print("artifact feature_columns:", feature_columns)
    print("X_input shape:", X_input.shape)
    print("=====================")
    
    raw_prediction = model.predict(X_input)[0]
    predicted_count = max(0, int(round(raw_prediction)))

    menu_col = f"{meal_type}_menu"
    menu_text_used = ""
    if menu_col in target_row.columns:
        menu_text_used = str(target_row.iloc[0][menu_col])

    prediction = store_prediction(
        prediction_date=prediction_date,
        meal_type=meal_type,
        predicted_count=predicted_count,
        model_name=model_file_name,
        overwrite=_overwrite, expected_revision=_expected_revision, actor=actor,
        input_features={
            "feature_columns": X_input.columns.tolist(),
            "feature_values": X_input.iloc[0].to_dict(),
            "menu_text_used": menu_text_used,
            "artifact_target": artifact.get("target"),
            "best_model_name": artifact.get("best_model_name"),
            "test_mae": artifact.get("test_mae"),
        },
    )
    return prediction
