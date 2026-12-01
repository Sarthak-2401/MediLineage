from functools import cache
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parents[3]
MODEL_PATH = ARTIFACTS / "diabetes_model.keras"
SCALER_PATH = ARTIFACTS / "scaler.save"
FIELDS = ("glucose", "blood_pressure", "skin_thickness", "insulin", "bmi", "age")
COLUMNS = ("Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI", "Age")


class DiabetesModelUnavailable(Exception):
    pass


@cache
def load_pipeline():
    from joblib import load
    from tensorflow import keras

    scaler = load(SCALER_PATH)
    if tuple(getattr(scaler, "feature_names_in_", ())) != COLUMNS:
        raise DiabetesModelUnavailable("The saved scaler does not match the original model inputs.")

    model = keras.models.load_model(MODEL_PATH, compile=False)
    if model.input_shape != (None, len(FIELDS)) or model.output_shape != (None, 1):
        raise DiabetesModelUnavailable("The saved model does not match the original diabetes classifier.")
    return scaler, model


def predict_diabetes(inputs):
    try:
        from pandas import DataFrame

        scaler, model = load_pipeline()
        features = DataFrame([[inputs[field] for field in FIELDS]], columns=COLUMNS)
        score = float(model(scaler.transform(features), training=False)[0, 0])
    except ImportError as error:
        raise DiabetesModelUnavailable("Install the backend requirements and restart Flask to run the diabetes model.") from error
    except (OSError, ValueError, RuntimeError) as error:
        raise DiabetesModelUnavailable("The original diabetes model or scaler could not be used.") from error

    if not 0 <= score <= 1:
        raise DiabetesModelUnavailable("The original diabetes model returned an invalid score.")

    return {
        "probability": score * 100,
        "outcome": int(score > 0.5),
        "model": MODEL_PATH.name,
    }
