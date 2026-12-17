import csv
import time
from datetime import datetime

import psutil
import requests

from shared.service_config import PROJECT_ROOT, SERVICES


# Change this value to adjust how often the collector prints a sample.
COLLECTION_INTERVAL_SECONDS = 5

# Give each health endpoint a limited time to respond.
REQUEST_TIMEOUT_SECONDS = 2


def append_csv_rows(file_path, fieldnames, rows):
    """Append rows to a CSV file, adding its header when it is empty."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not file_path.exists() or file_path.stat().st_size == 0

    with file_path.open("a", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


def check_service_health(service):
    """Measure one service's health endpoint and return its result."""
    request_started = time.perf_counter()

    try:
        response = requests.get(
            service["health_url"],
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as error:
        # A failed request has no HTTP response time to report.
        return {
            "service_key": service["key"],
            "service": service["name"],
            "status": "unreachable",
            "is_reachable": False,
            "response_time_ms": None,
            "http_status": None,
            "detail": str(error),
        }

    # Measure only requests that received an HTTP response.
    response_time_ms = (time.perf_counter() - request_started) * 1000

    if response.status_code != 200:
        return {
            "service_key": service["key"],
            "service": service["name"],
            "status": "unhealthy",
            "is_reachable": True,
            "response_time_ms": response_time_ms,
            "http_status": response.status_code,
            "detail": "unexpected HTTP status",
        }

    try:
        health_data = response.json()
    except ValueError:
        return {
            "service_key": service["key"],
            "service": service["name"],
            "status": "unhealthy",
            "is_reachable": True,
            "response_time_ms": response_time_ms,
            "http_status": response.status_code,
            "detail": "response was not valid JSON",
        }

    if not isinstance(health_data, dict):
        return {
            "service_key": service["key"],
            "service": service["name"],
            "status": "unhealthy",
            "is_reachable": True,
            "response_time_ms": response_time_ms,
            "http_status": response.status_code,
            "detail": "response JSON was not an object",
        }

    expected_values = {
        "service": service["name"],
        "status": "healthy",
        "port": service["port"],
    }
    for field, expected_value in expected_values.items():
        if health_data.get(field) != expected_value:
            return {
                "service_key": service["key"],
                "service": service["name"],
                "status": "unhealthy",
                "is_reachable": True,
                "response_time_ms": response_time_ms,
                "http_status": response.status_code,
                "detail": "unexpected {!r} value in health data".format(field),
            }

    return {
        "service_key": service["key"],
        "service": service["name"],
        "status": "healthy",
        "is_reachable": True,
        "response_time_ms": response_time_ms,
        "http_status": response.status_code,
        "detail": "health check passed",
    }


def collect_service_health():
    """Return one reusable probe result for each configured service."""
    return [check_service_health(service) for service in SERVICES]


def collect_and_display_metrics():
    """Collect system-wide usage and print health results for all services."""
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    cpu_percent = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory()
    service_results = collect_service_health()

    print("\nSmartHeal Metrics - {}".format(timestamp))
    print("System CPU usage: {:.1f}%".format(cpu_percent))
    print(
        "System memory usage: {:.1f}% ({:.1f} MiB used of {:.1f} MiB)".format(
            memory.percent,
            memory.used / (1024 * 1024),
            memory.total / (1024 * 1024),
        )
    )
    print("Service health:")

    for result in service_results:
        if result["http_status"] is None:
            http_status = "no HTTP response"
        else:
            http_status = "HTTP {}".format(result["http_status"])

        if result["response_time_ms"] is None:
            response_time = "N/A"
        else:
            response_time = "{:.2f} ms".format(result["response_time_ms"])

        print(
            "  {}: {} | {} | {} | {}".format(
                result["service"],
                result["status"],
                http_status,
                response_time,
                result["detail"],
            )
        )

    append_csv_rows(
        PROJECT_ROOT / "logs" / "system_metrics.csv",
        [
            "timestamp",
            "cpu_usage_percent",
            "memory_percent",
            "memory_used_bytes",
            "memory_total_bytes",
        ],
        [
            {
                "timestamp": timestamp,
                "cpu_usage_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_used_bytes": memory.used,
                "memory_total_bytes": memory.total,
            }
        ],
    )
    append_csv_rows(
        PROJECT_ROOT / "logs" / "service_metrics.csv",
        [
            "timestamp",
            "service_name",
            "status",
            "response_time_ms",
            "http_status",
        ],
        [
            {
                "timestamp": timestamp,
                "service_name": result["service"],
                "status": result["status"],
                "response_time_ms": result["response_time_ms"],
                "http_status": result["http_status"],
            }
            for result in service_results
        ],
    )


def run_collector(interval_seconds=COLLECTION_INTERVAL_SECONDS):
    """Collect metrics repeatedly until the user presses Ctrl+C."""
    if interval_seconds <= 0:
        raise ValueError("The collection interval must be greater than zero.")

    # The first non-blocking CPU reading only initializes psutil's measurement.
    psutil.cpu_percent(interval=None)
    print(
        "Metrics collection started (interval: {} seconds). Press Ctrl+C to exit."
        .format(interval_seconds)
    )

    try:
        while True:
            time.sleep(interval_seconds)
            collect_and_display_metrics()
    except KeyboardInterrupt:
        print("\nMetrics collection stopped.")


if __name__ == "__main__":
    run_collector()
