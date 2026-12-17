from datetime import datetime
import uuid

from central_server.database import (
    get_device_history,
    get_latest_systems,
    get_service_history,
    initialize_database,
    save_submission,
)


TEST_DEVICE_ID = "TEST-DB-{}".format(uuid.uuid4().hex)
TEST_HOSTNAME = "TEST-DB-01"

device_metrics = {
    "device_id": TEST_DEVICE_ID,
    "hostname": TEST_HOSTNAME,
    "cpu_usage_percent": 24.5,
    "memory_percent": 41.0,
}

device_diagnosis = {
    "fault_type": ["normal"],
    "severity": "none",
    "detected_metrics": {
        "cpu_usage_percent": 24.5,
        "memory_percent": 41.0,
        "cpu_threshold_exceeded": False,
        "memory_threshold_exceeded": False,
    },
    "explanation": "CPU and memory are below their high-usage thresholds.",
}

service_results = [
    {
        "service_key": "api_gateway",
        "service": "API Gateway",
        "status": "healthy",
        "is_reachable": True,
        "response_time_ms": 45.7,
        "http_status": 200,
        "detail": "Synthetic healthy service response.",
        "diagnosis": {
            "service_key": "api_gateway",
            "service": "API Gateway",
            "health_status": "healthy",
            "severity": "none",
            "findings": ["healthy"],
            "alerts": [],
            "response_time_ms": 45.7,
            "http_status": 200,
        },
    },
    {
        "service_key": "database_service",
        "service": "Database Service",
        "status": "unreachable",
        "is_reachable": False,
        "response_time_ms": None,
        "http_status": None,
        "detail": "Synthetic connection failure.",
        "diagnosis": {
            "service_key": "database_service",
            "service": "Database Service",
            "health_status": "unreachable",
            "severity": "critical",
            "findings": ["service_down"],
            "alerts": [
                "Database Service is unreachable; check service availability."
            ],
            "response_time_ms": None,
            "http_status": None,
        },
    },
]


def report_test(test_name, test_function):
    """Run one assertion group and print a clear result."""
    try:
        test_function()
    except Exception as error:
        print("FAIL: {} - {}".format(test_name, error))
        return False

    print("PASS: {}".format(test_name))
    return True


def test_database_functions():
    save_result = {}

    def test_save_submission():
        save_result["ids"] = save_submission(
            device_metrics,
            device_diagnosis,
            service_results,
        )
        assert isinstance(save_result["ids"]["metric_id"], int)
        assert len(save_result["ids"]["observation_ids"]) == 2

    def test_latest_system_information():
        systems = get_latest_systems()
        assert TEST_DEVICE_ID in systems

        system = systems[TEST_DEVICE_ID]
        assert system["device_id"] == TEST_DEVICE_ID
        assert system["hostname"] == TEST_HOSTNAME
        assert system["cpu_usage_percent"] == device_metrics[
            "cpu_usage_percent"
        ]
        assert system["memory_percent"] == device_metrics["memory_percent"]
        assert system["device_diagnosis"] == device_diagnosis

        received_at = system["server_received_at"]
        assert isinstance(received_at, str) and received_at
        datetime.fromisoformat(received_at)

        services = system["services"]
        assert set(services) == {"api_gateway", "database_service"}
        assert services["api_gateway"]["status"] == "healthy"
        assert services["database_service"]["status"] == "unreachable"
        assert services["database_service"]["response_time_ms"] is None
        assert services["database_service"]["http_status"] is None

    def test_device_history():
        history = get_device_history(TEST_DEVICE_ID)
        assert len(history) == 1

        latest_record = history[-1]
        assert latest_record["device_id"] == TEST_DEVICE_ID
        assert latest_record["hostname"] == TEST_HOSTNAME
        assert latest_record["cpu_usage_percent"] == device_metrics[
            "cpu_usage_percent"
        ]
        assert latest_record["memory_percent"] == device_metrics[
            "memory_percent"
        ]
        assert latest_record["device_diagnosis"] == device_diagnosis

    def test_healthy_service_history():
        history = get_service_history(TEST_DEVICE_ID, "api_gateway")
        assert len(history) == 1

        latest_record = history[-1]
        assert latest_record["status"] == "healthy"
        assert latest_record["is_reachable"] is True
        assert latest_record["response_time_ms"] == 45.7
        assert latest_record["http_status"] == 200
        assert latest_record["diagnosis"]["findings"] == ["healthy"]

    def test_unreachable_service_history():
        history = get_service_history(TEST_DEVICE_ID, "database_service")
        assert len(history) == 1

        latest_record = history[-1]
        assert latest_record["status"] == "unreachable"
        assert latest_record["is_reachable"] is False
        assert latest_record["response_time_ms"] is None
        assert latest_record["http_status"] is None
        assert latest_record["diagnosis"]["findings"] == ["service_down"]

    if not report_test("Database initialization", initialize_database):
        print("SKIPPED: Submission save (database initialization failed)")
        print("SKIPPED: Latest system information (submission was not saved)")
        print("SKIPPED: Device history (submission was not saved)")
        print("SKIPPED: Healthy service history (submission was not saved)")
        print("SKIPPED: Unreachable service history (submission was not saved)")
        return

    if not report_test("Submission save", test_save_submission):
        print("SKIPPED: Latest system information (submission save failed)")
        print("SKIPPED: Device history (submission save failed)")
        print("SKIPPED: Healthy service history (submission save failed)")
        print("SKIPPED: Unreachable service history (submission save failed)")
        return

    report_test("Latest system information", test_latest_system_information)
    report_test("Device history", test_device_history)
    report_test("Healthy service history", test_healthy_service_history)
    report_test("Unreachable service history", test_unreachable_service_history)


if __name__ == "__main__":
    test_database_functions()
