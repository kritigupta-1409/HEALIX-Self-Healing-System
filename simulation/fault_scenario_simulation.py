import json
import os
from pathlib import Path

import requests


SERVER_URL = "http://127.0.0.1:5000/api/metrics"
REQUEST_TIMEOUT_SECONDS = 8
DEVICE_HOSTNAMES = {
    "LAB-PC-001": "LAB-PC-01",
    "LAB-PC-002": "LAB-PC-02",
    "LAB-PC-003": "LAB-PC-03",
}


def create_service_observation(
    status,
    is_reachable,
    response_time_ms,
    http_status,
    detail,
    service_key="api_gateway",
    service="API Gateway",
):
    """Build a service observation that matches the Central Server contract."""
    return {
        "service_key": service_key,
        "service": service,
        "status": status,
        "is_reachable": is_reachable,
        "response_time_ms": response_time_ms,
        "http_status": http_status,
        "detail": detail,
    }


healthy_service = create_service_observation(
    status="healthy",
    is_reachable=True,
    response_time_ms=100.0,
    http_status=200,
    detail="Synthetic healthy response.",
)

scenarios = [
    {
        "name": "Normal",
        "device_id": "LAB-PC-001",
        "cpu_usage_percent": 25.0,
        "memory_percent": 45.0,
        "service_metrics": [healthy_service],
    },
    {
        "name": "High CPU",
        "device_id": "LAB-PC-003",
        "cpu_usage_percent": 96.0,
        "memory_percent": 55.0,
        "service_metrics": [healthy_service],
    },
    {
        "name": "High memory",
        "device_id": "LAB-PC-002",
        "cpu_usage_percent": 35.0,
        "memory_percent": 94.0,
        "service_metrics": [healthy_service],
    },
    {
        "name": "High latency",
        "device_id": "LAB-PC-001",
        "cpu_usage_percent": 25.0,
        "memory_percent": 45.0,
        "service_metrics": [
            create_service_observation(
                status="healthy",
                is_reachable=True,
                response_time_ms=1500.0,
                http_status=200,
                detail="Synthetic high-latency response.",
            )
        ],
    },
    {
        "name": "Service unreachable",
        "device_id": "LAB-PC-002",
        "cpu_usage_percent": 25.0,
        "memory_percent": 45.0,
        "service_metrics": [
            create_service_observation(
                status="unreachable",
                is_reachable=False,
                response_time_ms=None,
                http_status=None,
                detail="Synthetic connection failure.",
            )
        ],
    },
    {
        "name": "Unhealthy service",
        "device_id": "LAB-PC-003",
        "cpu_usage_percent": 25.0,
        "memory_percent": 45.0,
        "service_metrics": [
            create_service_observation(
                status="unhealthy",
                is_reachable=True,
                response_time_ms=100.0,
                http_status=503,
                detail="Synthetic HTTP 503 response.",
            )
        ],
    },
    {
        "name": "Simultaneous faults",
        "device_id": "LAB-PC-001",
        "cpu_usage_percent": 96.0,
        "memory_percent": 94.0,
        "service_metrics": [
            create_service_observation(
                status="healthy",
                is_reachable=True,
                response_time_ms=1500.0,
                http_status=200,
                detail="Synthetic high-latency response.",
            ),
            create_service_observation(
                status="unreachable",
                is_reachable=False,
                response_time_ms=None,
                http_status=None,
                detail="Synthetic connection failure.",
                service_key="auth_service",
                service="Auth Service",
            ),
        ],
    },
]


def load_simulated_tokens():
    """Load device tokens without displaying or logging their values."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        print("LOCALAPPDATA is not set; simulated credentials are unavailable.")
        return None

    token_file = (
        Path(local_app_data)
        / "SmartHeal"
        / "simulated_device_tokens.json"
    )
    if not token_file.is_file():
        print("Simulated device credentials were not found.")
        return None

    try:
        with open(token_file, "r", encoding="utf-8") as file:
            tokens = json.load(file)
    except (OSError, json.JSONDecodeError):
        print("Simulated device credentials could not be loaded.")
        return None

    if not isinstance(tokens, dict):
        print("Simulated device credentials have an invalid format.")
        return None

    return tokens


def print_response_details(scenario_name, response):
    """Print diagnosis results from a parsed JSON server response."""
    print(
        "{} - HTTP {}".format(
            scenario_name,
            response.status_code,
        )
    )

    try:
        response_data = response.json()
    except ValueError:
        print("  The server response was not valid JSON.")
        return

    if not isinstance(response_data, dict):
        print("  The server returned an unexpected JSON format.")
        return

    if "error" in response_data:
        print("  Server error: {}".format(response_data["error"]))

    print(
        "  Device diagnosis: {}".format(
            response_data.get("device_diagnosis", "not provided")
        )
    )

    service_results = response_data.get("service_results", [])
    if isinstance(service_results, list):
        for service_result in service_results:
            if not isinstance(service_result, dict):
                continue
            print(
                "  Service {} diagnosis: {}".format(
                    service_result.get("service", "unknown"),
                    service_result.get("diagnosis", "not provided"),
                )
            )

    validation_errors = response_data.get("validation_errors")
    if validation_errors:
        print("  Validation errors: {}".format(validation_errors))


def simulate_fault_scenarios():
    """Send authenticated synthetic metrics for each defined scenario."""
    tokens = load_simulated_tokens()
    if tokens is None:
        return

    print("Starting authenticated SmartHeal fault-scenario simulation.\n")

    for scenario in scenarios:
        scenario_name = scenario["name"]
        device_id = scenario["device_id"]
        token = tokens.get(device_id)

        if not isinstance(token, str) or not token.strip():
            print(
                "{} - skipped; no token is registered for {}.".format(
                    scenario_name,
                    device_id,
                )
            )
            continue

        payload = {
            "device_id": device_id,
            "hostname": DEVICE_HOSTNAMES[device_id],
            "cpu_usage_percent": scenario["cpu_usage_percent"],
            "memory_percent": scenario["memory_percent"],
            "service_metrics": scenario["service_metrics"],
        }
        headers = {
            "Authorization": "Bearer {}".format(token),
        }

        try:
            response = requests.post(
                SERVER_URL,
                json=payload,
                headers=headers,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException:
            print(
                "{} - request failed; continuing with the next scenario."
                .format(scenario_name)
            )
            continue

        print_response_details(scenario_name, response)

    print("\nFault-scenario simulation completed.")


if __name__ == "__main__":
    simulate_fault_scenarios()
