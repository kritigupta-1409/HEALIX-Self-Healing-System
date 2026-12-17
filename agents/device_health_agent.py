import math


class DeviceHealthAgent:
    """Detect device-level CPU and memory conditions using simple rules."""

    CPU_HIGH_THRESHOLD = 90
    MEMORY_HIGH_THRESHOLD = 90

    @staticmethod
    def _validate_percentage(value, metric_name):
        """Check that one percentage is a finite number from 0 to 100."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(
                "{} must be a numeric value between 0 and 100.".format(
                    metric_name
                )
            )

        try:
            is_finite = math.isfinite(value)
        except OverflowError:
            is_finite = False

        if not is_finite or not 0 <= value <= 100:
            raise ValueError(
                "{} must be a finite value between 0 and 100.".format(
                    metric_name
                )
            )

    def diagnose(self, metrics):
        """Return device-level fault labels and the metrics that triggered them."""
        if not isinstance(metrics, dict):
            raise ValueError("Device metrics must be provided as a dictionary.")

        required_metrics = ("cpu_usage_percent", "memory_percent")
        for metric_name in required_metrics:
            if metric_name not in metrics:
                raise ValueError(
                    "Missing required device metric: {}.".format(metric_name)
                )
            self._validate_percentage(metrics[metric_name], metric_name)

        cpu_usage = metrics["cpu_usage_percent"]
        memory_usage = metrics["memory_percent"]
        high_cpu = cpu_usage >= self.CPU_HIGH_THRESHOLD
        high_memory = memory_usage >= self.MEMORY_HIGH_THRESHOLD

        # A list allows this device-level detector to report simultaneous faults.
        fault_types = []
        if high_cpu:
            fault_types.append("high_cpu")
        if high_memory:
            fault_types.append("high_memory")
        if not fault_types:
            fault_types.append("normal")

        if fault_types == ["normal"]:
            severity = "none"
            explanation = (
                "CPU and memory are both below their high-usage thresholds."
            )
        else:
            severity = "high"
            explanations = []
            if high_cpu:
                explanations.append(
                    "CPU usage is at or above the 90% high threshold."
                )
            if high_memory:
                explanations.append(
                    "Memory usage is at or above the 90% high threshold."
                )
            explanation = " ".join(explanations)

        return {
            "fault_type": fault_types,
            "severity": severity,
            "detected_metrics": {
                "cpu_usage_percent": cpu_usage,
                "memory_percent": memory_usage,
                "cpu_threshold_exceeded": high_cpu,
                "memory_threshold_exceeded": high_memory,
            },
            "explanation": explanation,
        }


if __name__ == "__main__":
    # Check normal, individual high readings, and simultaneous high readings.
    agent = DeviceHealthAgent()
    test_cases = [
        (
            "Normal",
            {"cpu_usage_percent": 45, "memory_percent": 60},
            ["normal"],
        ),
        (
            "High CPU",
            {"cpu_usage_percent": 90, "memory_percent": 60},
            ["high_cpu"],
        ),
        (
            "High memory",
            {"cpu_usage_percent": 60, "memory_percent": 90},
            ["high_memory"],
        ),
        (
            "Both high",
            {"cpu_usage_percent": 95, "memory_percent": 96},
            ["high_cpu", "high_memory"],
        ),
    ]

    for name, metrics, expected_faults in test_cases:
        result = agent.diagnose(metrics)
        assert result["fault_type"] == expected_faults
        print("{} test passed: {}".format(name, result))

    # Invalid inputs should raise clear ValueError messages.
    invalid_cases = [
        {"cpu_usage_percent": True, "memory_percent": 50},
        {"cpu_usage_percent": 50, "memory_percent": float("nan")},
        {"cpu_usage_percent": 101, "memory_percent": 50},
        {"cpu_usage_percent": 50},
    ]
    for invalid_metrics in invalid_cases:
        try:
            agent.diagnose(invalid_metrics)
        except ValueError as error:
            print("Invalid-input test passed: {}".format(error))
        else:
            raise AssertionError("Invalid metrics were not rejected.")
