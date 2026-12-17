
import math
import joblib
import pandas as pd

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
            "response_time_ms",
            "is_reachable",
        ]

        for feature in required_features:
            if feature not in metrics:
                raise ValueError(f"Missing required metric: {feature}")

            value = metrics.get(feature)

            if feature == "is_reachable":
                if not isinstance(value, bool):
                    raise ValueError(
                        "is_reachable must be a Boolean value"
                    )
            elif feature == "response_time_ms" and value is None:
                # A down service may not have a response time.
                continue
            else:
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                ):
                    raise ValueError(
                        f"Invalid value for {feature}"
                    )

                if feature in [
                    "cpu_usage_percent",
                    "memory_percent"
                ] and not 0 <= value <= 100:
                    raise ValueError(
                        f"{feature} must be between 0 and 100"
                    )

                if feature == "response_time_ms" and value < 0:
                    raise ValueError(
                        "Response time cannot be negative"
                    )

        # Use a DataFrame with the exact training feature names.
        input_data = pd.DataFrame([{
            "cpu_usage_percent": metrics.get(
                "cpu_usage_percent"
            ),
            "memory_percent": metrics.get(
                "memory_percent"
            ),
            "response_time_ms": metrics.get(
                "response_time_ms"
            ),
            "is_reachable": int(metrics.get("is_reachable"))
        }])

        # Predict the fault type.
        prediction = self.model.predict(input_data)[0]

        # Calculate prediction confidence.
        probabilities = self.model.predict_proba(input_data)[0]

        confidence = max(probabilities) * 100

        # Initial severity classification.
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
            "confidence_percent": round(
                float(confidence), 2
            ),
            "severity": severity
        }



if __name__ == "__main__":

    agent = FaultDetectionAgent()

    test_scenarios = [
        {
            "name": "Normal System",
            "cpu_usage_percent": 20.0,
            "memory_percent": 40.0,
            "response_time_ms": 100.0,
            "is_reachable": True,
        },
        {
            "name": "High CPU Usage",
            "cpu_usage_percent": 96.0,
            "memory_percent": 55.0,
            "response_time_ms": 120.0,
            "is_reachable": True,
        },
        {
            "name": "High Memory Usage",
            "cpu_usage_percent": 30.0,
            "memory_percent": 95.0,
            "response_time_ms": 120.0,
            "is_reachable": True,
        },
        {
            "name": "High Response Time",
            "cpu_usage_percent": 30.0,
            "memory_percent": 45.0,
            "response_time_ms": 1500.0,
            "is_reachable": True,
        },
        {
            "name": "Service Down",
            "cpu_usage_percent": 35.0,
            "memory_percent": 50.0,
            "response_time_ms": None,
            "is_reachable": False,
        }
    ]

    for scenario in test_scenarios:

        metrics = {
            key: value
            for key, value in scenario.items()
            if key != "name"
        }

        result = agent.diagnose(metrics)

        print(f"\nScenario: {scenario['name']}")
        print("Predicted fault type:", result["fault_type"])
        print(
            "Confidence: {:.2f}%".format(
                result["confidence_percent"]
            )
        )
        print("Severity:", result["severity"])
