import math


class ServiceHealthAgent:
    """Classify individual service observations without using device metrics."""

    LATENCY_THRESHOLD_MS = 1000
    VALID_STATUSES = {"healthy", "unhealthy", "unreachable"}

    def diagnose(self, observation):
        """Return health findings and alerts for one service observation."""
        if not isinstance(observation, dict):
            raise ValueError("Service observation must be a dictionary.")

        required_fields = (
            "service_key",
            "service",
            "status",
            "is_reachable",
            "response_time_ms",
            "http_status",
        )
        for field in required_fields:
            if field not in observation:
                raise ValueError(
                    "Service observation is missing required field: {}."
                    .format(field)
                )

        service_key = observation["service_key"]
        if not isinstance(service_key, str) or not service_key.strip():
            raise ValueError("service_key must be a non-empty string.")

        service = observation["service"]
        if not isinstance(service, str) or not service.strip():
            raise ValueError("service must be a non-empty string.")

        status = observation["status"]
        if not isinstance(status, str) or status not in self.VALID_STATUSES:
            raise ValueError(
                "status must be healthy, unhealthy, or unreachable."
            )

        is_reachable = observation["is_reachable"]
        if not isinstance(is_reachable, bool):
            raise ValueError("is_reachable must be a Boolean value.")

        response_time_ms = observation["response_time_ms"]
        if response_time_ms is not None:
            if (
                isinstance(response_time_ms, bool)
                or not isinstance(response_time_ms, (int, float))
                or response_time_ms < 0
            ):
                raise ValueError(
                    "response_time_ms must be a non-negative finite number "
                    "or None."
                )
            try:
                response_time_is_finite = math.isfinite(response_time_ms)
            except OverflowError:
                response_time_is_finite = False
            if not response_time_is_finite:
                raise ValueError(
                    "response_time_ms must be a non-negative finite number "
                    "or None."
                )

        http_status = observation["http_status"]
        if http_status is not None and (
            isinstance(http_status, bool)
            or not isinstance(http_status, int)
            or not 100 <= http_status <= 599
        ):
            raise ValueError(
                "http_status must be an integer from 100 to 599 or None."
            )

        # Match the collector contract: only failed probes lack an HTTP response.
        if status == "unreachable":
            if (
                is_reachable
                or response_time_ms is not None
                or http_status is not None
            ):
                raise ValueError(
                    "unreachable observations must have "
                    "is_reachable=False, response_time_ms=None, and "
                    "http_status=None."
                )
        else:
            if (
                not is_reachable
                or response_time_ms is None
                or http_status is None
            ):
                raise ValueError(
                    "reachable observations must have "
                    "is_reachable=True, a response time, and an HTTP status."
                )
            if status == "healthy" and http_status != 200:
                raise ValueError(
                    "healthy observations must have HTTP status 200."
                )

        findings = []
        alerts = []

        if status == "unreachable":
            findings.append("service_down")
            alerts.append(
                "{} is unreachable; check service availability.".format(
                    service
                )
            )
            severity = "critical"
            health_status = "unreachable"
        else:
            health_status = status

            if status == "unhealthy":
                findings.append("unhealthy")
                alerts.append(
                    "{} responded but reported an unhealthy HTTP result."
                    .format(service)
                )
                # HTTP-level failures are alerts only; no recovery is proposed.
                severity = "high"
            else:
                severity = "none"

            if (
                status == "healthy"
                and response_time_ms < self.LATENCY_THRESHOLD_MS
            ):
                findings.append("healthy")

            if response_time_ms >= self.LATENCY_THRESHOLD_MS:
                findings.append("high_latency")
                alerts.append(
                    "{} response time is {:.2f} ms (threshold: {} ms)."
                    .format(
                        service,
                        response_time_ms,
                        self.LATENCY_THRESHOLD_MS,
                    )
                )
                if severity == "none":
                    severity = "medium"

        return {
            "service_key": service_key.strip(),
            "service": service.strip(),
            "health_status": health_status,
            "severity": severity,
            "findings": findings,
            "alerts": alerts,
            "response_time_ms": response_time_ms,
            "http_status": http_status,
        }


if __name__ == "__main__":
    agent = ServiceHealthAgent()

    test_cases = [
        (
            "Healthy service",
            {
                "service_key": "api_gateway",
                "service": "API Gateway",
                "status": "healthy",
                "is_reachable": True,
                "response_time_ms": 120.0,
                "http_status": 200,
            },
            ["healthy"],
        ),
        (
            "High latency",
            {
                "service_key": "api_gateway",
                "service": "API Gateway",
                "status": "healthy",
                "is_reachable": True,
                "response_time_ms": 1000.0,
                "http_status": 200,
            },
            ["high_latency"],
        ),
        (
            "Unreachable service",
            {
                "service_key": "database_service",
                "service": "Database Service",
                "status": "unreachable",
                "is_reachable": False,
                "response_time_ms": None,
                "http_status": None,
            },
            ["service_down"],
        ),
        (
            "Reachable HTTP error",
            {
                "service_key": "auth_service",
                "service": "Auth Service",
                "status": "unhealthy",
                "is_reachable": True,
                "response_time_ms": 80.0,
                "http_status": 503,
            },
            ["unhealthy"],
        ),
        (
            "HTTP error and high latency",
            {
                "service_key": "notification_service",
                "service": "Notification Service",
                "status": "unhealthy",
                "is_reachable": True,
                "response_time_ms": 1500.0,
                "http_status": 503,
            },
            ["unhealthy", "high_latency"],
        ),
    ]

    for name, observation, expected_findings in test_cases:
        result = agent.diagnose(observation)
        assert result["findings"] == expected_findings
        print("{} test passed: {}".format(name, result))

    invalid_cases = [
        None,
        {
            "service_key": "api_gateway",
            "service": "API Gateway",
            "status": "healthy",
            "is_reachable": True,
            "response_time_ms": 10.0,
        },
        {
            "service_key": "api_gateway",
            "service": "API Gateway",
            "status": "unreachable",
            "is_reachable": False,
            "response_time_ms": 5.0,
            "http_status": None,
        },
        {
            "service_key": "api_gateway",
            "service": "API Gateway",
            "status": "healthy",
            "is_reachable": True,
            "response_time_ms": 10.0,
            "http_status": True,
        },
    ]
    for invalid_observation in invalid_cases:
        try:
            agent.diagnose(invalid_observation)
        except ValueError as error:
            print("Invalid-input test passed: {}".format(error))
        else:
            raise AssertionError("Invalid service observation was not rejected.")
