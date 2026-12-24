
import joblib
from pathlib import Path


# Locate the trained Random Forest model.
MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "simulation"
    / "random_forest_model.joblib"
)


class FaultDetectionAgent:

    def __init__(self):
        """Load the trained ML model."""

        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Trained model not found: {MODEL_PATH}"
            )

        self.model = joblib.load(MODEL_PATH)

        print("FDD Agent initialized successfully.")
        print("Random Forest model loaded.")

    def diagnose(self, metrics):
        """Predict the fault type from system metrics."""

        required_features = [
            "cpu_usage_percent",
            "memory_percent",
            "response_time_ms"
        ]

        for feature in required_features:
            value = metrics.get(feature)

            if value is not None:
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                ):
                    raise ValueError(f"Invalid value for {feature}")

                if feature in [
                    "cpu_usage_percent",
                    "memory_percent"
                ] and not 0 <= value <= 100:
                    raise ValueError(f"{feature} must be between 0 and 100")

                if feature == "response_time_ms" and value < 0:
                    raise ValueError("Response time cannot be negative")

        # Maintain the exact feature order used during model training.
        input_data = [[
            metrics.get("cpu_usage_percent"),
            metrics.get("memory_percent"),
            metrics.get("response_time_ms")
        ]]

        prediction = self.model.predict(input_data)[0]

        probabilities = self.model.predict_proba(input_data)[0]

        confidence = max(probabilities) * 100

        # Assign an initial severity based on the predicted fault.
        severity_levels = {
            "normal": "none",
            "high_cpu": "high",
            "high_memory": "high",
            "high_latency": "medium",
            "service_down": "critical"
        }

        severity = severity_levels.get(
            prediction,
            "unknown"
        )

        return {
            "fault_type": str(prediction),
            "confidence_percent": round(float(confidence), 2),
            "severity": severity
        }


if __name__ == "__main__":

    agent = FaultDetectionAgent()

    # Sample metrics for testing.
    sample_metrics = {
        "cpu_usage_percent": 96.0,
        "memory_percent": 55.0,
        "response_time_ms": 120.0
    }

    result = agent.diagnose(sample_metrics)

    print("\nFault Diagnosis Result:")
    print(result)
