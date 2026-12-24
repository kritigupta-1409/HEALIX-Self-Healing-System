import json
import math
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIRECTORY = PROJECT_ROOT / "data"
DATABASE_PATH = DATA_DIRECTORY / "smartheal.db"


@contextmanager
def _connection():
    """Open a transactional SQLite connection and always close it."""
    DATA_DIRECTORY.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(DATABASE_PATH), timeout=10)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def _require_non_empty_string(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string.".format(field_name))
    return value.strip()


def _normalize_timestamp(value, field_name):
    """Validate an ISO timestamp and normalize it to UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty ISO timestamp.".format(
            field_name
        ))

    try:
        timestamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(
            "{} must be a valid ISO timestamp.".format(field_name)
        ) from error

    if timestamp.tzinfo is None:
        raise ValueError(
            "{} must include a timezone.".format(field_name)
        )

    return timestamp.astimezone(timezone.utc).isoformat()


def _validate_percentage(value, field_name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            "{} must be a finite number between 0 and 100.".format(
                field_name
            )
        )

    try:
        is_finite = math.isfinite(value)
    except OverflowError:
        is_finite = False

    if not is_finite or not 0 <= value <= 100:
        raise ValueError(
            "{} must be a finite number between 0 and 100.".format(
                field_name
            )
        )


def _json_text(value, field_name):
    try:
        return json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "{} must contain JSON-compatible data.".format(field_name)
        ) from error


def _decode_json(value, field_name):
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise RuntimeError(
            "Stored {} data is not valid JSON.".format(field_name)
        ) from error


def _validate_device_diagnosis(diagnosis):
    if not isinstance(diagnosis, dict):
        raise ValueError("device_diagnosis must be a dictionary.")

    required_fields = (
        "fault_type",
        "severity",
        "detected_metrics",
        "explanation",
    )
    missing_fields = [
        field for field in required_fields if field not in diagnosis
    ]
    if missing_fields:
        raise ValueError(
            "device_diagnosis is missing required fields: {}.".format(
                ", ".join(missing_fields)
            )
        )

    if not isinstance(diagnosis["fault_type"], list):
        raise ValueError("device_diagnosis.fault_type must be a list.")
    if not isinstance(diagnosis["severity"], str):
        raise ValueError("device_diagnosis.severity must be a string.")
    if not isinstance(diagnosis["detected_metrics"], dict):
        raise ValueError(
            "device_diagnosis.detected_metrics must be a dictionary."
        )
    if not isinstance(diagnosis["explanation"], str):
        raise ValueError("device_diagnosis.explanation must be a string.")

    return {
        "fault_type": _json_text(
            diagnosis["fault_type"],
            "device_diagnosis.fault_type",
        ),
        "severity": diagnosis["severity"],
        "detected_metrics": _json_text(
            diagnosis["detected_metrics"],
            "device_diagnosis.detected_metrics",
        ),
        "explanation": diagnosis["explanation"],
    }


def _validate_service_result(service_result, default_timestamp):
    if not isinstance(service_result, dict):
        raise ValueError("Each service result must be a dictionary.")

    required_fields = (
        "service_key",
        "service",
        "status",
        "is_reachable",
        "response_time_ms",
        "http_status",
        "detail",
        "diagnosis",
    )
    missing_fields = [
        field for field in required_fields if field not in service_result
    ]
    if missing_fields:
        raise ValueError(
            "Service result is missing required fields: {}.".format(
                ", ".join(missing_fields)
            )
        )

    service_key = _require_non_empty_string(
        service_result["service_key"],
        "service_key",
    )
    service = _require_non_empty_string(
        service_result["service"],
        "service",
    )
    status = service_result["status"]
    if (
        not isinstance(status, str)
        or status not in {"healthy", "unhealthy", "unreachable"}
    ):
        raise ValueError(
            "service status must be healthy, unhealthy, or unreachable."
        )

    is_reachable = service_result["is_reachable"]
    if not isinstance(is_reachable, bool):
        raise ValueError("service is_reachable must be a Boolean.")

    response_time_ms = service_result["response_time_ms"]
    if response_time_ms is not None:
        if (
            isinstance(response_time_ms, bool)
            or not isinstance(response_time_ms, (int, float))
            or response_time_ms < 0
        ):
            raise ValueError(
                "service response_time_ms must be a finite, non-negative "
                "number or None."
            )
        try:
            response_time_is_finite = math.isfinite(response_time_ms)
        except OverflowError:
            response_time_is_finite = False
        if not response_time_is_finite:
            raise ValueError(
                "service response_time_ms must be a finite, non-negative "
                "number or None."
            )

    http_status = service_result["http_status"]
    if http_status is not None and (
        isinstance(http_status, bool)
        or not isinstance(http_status, int)
        or not 100 <= http_status <= 599
    ):
        raise ValueError(
            "service http_status must be an HTTP status code or None."
        )

    if status == "unreachable":
        if is_reachable or response_time_ms is not None or http_status is not None:
            raise ValueError(
                "Unreachable services must have is_reachable=False and "
                "response_time_ms and http_status set to None."
            )
    elif (
        not is_reachable
        or response_time_ms is None
        or http_status is None
    ):
        raise ValueError(
            "Reachable services must have a response time and HTTP status."
        )
    elif status == "healthy" and http_status != 200:
        raise ValueError("Healthy services must have HTTP status 200.")

    detail = service_result["detail"]
    if not isinstance(detail, str):
        raise ValueError("service detail must be a string.")

    diagnosis = service_result["diagnosis"]
    if not isinstance(diagnosis, dict):
        raise ValueError("service diagnosis must be a dictionary.")

    diagnosis_fields = (
        "health_status",
        "severity",
        "findings",
        "alerts",
    )
    missing_diagnosis_fields = [
        field for field in diagnosis_fields if field not in diagnosis
    ]
    if missing_diagnosis_fields:
        raise ValueError(
            "Service diagnosis is missing required fields: {}.".format(
                ", ".join(missing_diagnosis_fields)
            )
        )
    if not isinstance(diagnosis["health_status"], str):
        raise ValueError("service diagnosis health_status must be a string.")
    if not isinstance(diagnosis["severity"], str):
        raise ValueError("service diagnosis severity must be a string.")
    if not isinstance(diagnosis["findings"], list):
        raise ValueError("service diagnosis findings must be a list.")
    if not isinstance(diagnosis["alerts"], list):
        raise ValueError("service diagnosis alerts must be a list.")
    recovery_plan = diagnosis.get("recovery_plan")
    execution_result = diagnosis.get("execution_result")
    if not isinstance(recovery_plan, dict):
        raise ValueError("service recovery_plan must be a dictionary.")
    if not isinstance(execution_result, dict):
        raise ValueError("service execution_result must be a dictionary.")
    timestamp_value = service_result.get(
        "server_received_at",
        service_result.get("received_at", default_timestamp),
    )
    received_at = _normalize_timestamp(
        timestamp_value,
        "service received_at",
    )

    return {
        "service_key": service_key,
        "service": service,
        "status": status,
        "is_reachable": is_reachable,
        "response_time_ms": response_time_ms,
        "http_status": http_status,
        "detail": detail,
        "received_at": received_at,
        "health_status": diagnosis["health_status"],
        "severity": diagnosis["severity"],
        "findings": _json_text(
            diagnosis["findings"],
            "service diagnosis findings",
        ),

        "alerts": _json_text(
            diagnosis["alerts"],
            "service diagnosis alerts",
        ),
        "recovery_plan": _json_text(
            recovery_plan,
            "service recovery plan",
        ),
        "execution_result": _json_text(
            execution_result,
            "service execution result",
),
        "ml_workflow": (
            _validate_ml_workflow(service_result["ml_workflow"])
            if "ml_workflow" in service_result
            else None
        ),
    }
def _validate_ml_workflow(ml_workflow):
    """Validate and serialize the ML diagnosis, plan, and execution result."""
    if not isinstance(ml_workflow, dict):
        raise ValueError("ml_workflow must be a dictionary.")

    required_fields = (
        "diagnosis",
        "recovery_plan",
        "execution_result",
    )

    missing_fields = [
        field for field in required_fields if field not in ml_workflow
    ]

    if missing_fields:
        raise ValueError(
            "ML workflow is missing fields: {}.".format(
                ", ".join(missing_fields)
            )
        )

    diagnosis = ml_workflow["diagnosis"]
    recovery_plan = ml_workflow["recovery_plan"]
    execution_result = ml_workflow["execution_result"]

    if not all(
        isinstance(item, dict)
        for item in (diagnosis, recovery_plan, execution_result)
    ):
        raise ValueError("ML workflow components must be dictionaries.")

    diagnosis_fields = ("fault_type", "confidence_percent", "severity")
    plan_fields = (
    "fault_type",
    "severity",
    "proposed_actions",
    "requires_human_approval",
    "recovery_mode",
    "planning_reason",
)
    execution_fields = ("fault_type", "status", "verification")

    for name, data, fields in (
        ("diagnosis", diagnosis, diagnosis_fields),
        ("recovery_plan", recovery_plan, plan_fields),
        ("execution_result", execution_result, execution_fields),
    ):
        missing = [field for field in fields if field not in data]
        if missing:
            raise ValueError(
                "ML {} is missing fields: {}.".format(
                    name, ", ".join(missing)
                )
            )

    if not isinstance(diagnosis["fault_type"], str):
        raise ValueError("ML fault_type must be a string.")

    confidence = diagnosis["confidence_percent"]
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not math.isfinite(confidence)
        or not 0 <= confidence <= 100
    ):
        raise ValueError("ML confidence_percent must be between 0 and 100.")

    if not isinstance(recovery_plan["proposed_actions"], list):
        raise ValueError("proposed_actions must be a list.")

    if not isinstance(recovery_plan["requires_human_approval"], bool):
        raise ValueError("requires_human_approval must be a Boolean.")
    valid_recovery_modes = {
    "no_action",
    "autonomous_simulation",
    "human_approval",
}
    if recovery_plan["recovery_mode"] not in valid_recovery_modes:
      raise ValueError("Invalid recovery_mode.")
    if not isinstance(recovery_plan["planning_reason"], str):
        raise ValueError("planning_reason must be a string.")

    if not isinstance(execution_result["verification"], dict):
        raise ValueError("execution verification must be a dictionary.")

    return {
        "diagnosis": _json_text(diagnosis, "ML diagnosis"),
        "recovery_plan": _json_text(recovery_plan, "ML recovery plan"),
               "execution_result": _json_text(
            execution_result,
            "ML execution result",
        ),
    }



def initialize_database():
    """Create the SmartHeal database tables and indexes if needed."""
    schema_statements = (
        """
        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            hostname TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS device_metrics (
            metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            cpu_usage_percent REAL NOT NULL
                CHECK (cpu_usage_percent >= 0 AND cpu_usage_percent <= 100),
            memory_percent REAL NOT NULL
                CHECK (memory_percent >= 0 AND memory_percent <= 100),
            received_at TEXT NOT NULL,
            FOREIGN KEY (device_id) REFERENCES devices(device_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS device_diagnoses (
            metric_id INTEGER PRIMARY KEY,
            fault_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            detected_metrics TEXT NOT NULL,
            explanation TEXT NOT NULL,
            FOREIGN KEY (metric_id)
                REFERENCES device_metrics(metric_id)
                ON DELETE CASCADE
        )
        """,
        """
CREATE TABLE IF NOT EXISTS service_recovery_results (
    observation_id INTEGER PRIMARY KEY,
    recovery_plan TEXT NOT NULL,
    execution_result TEXT NOT NULL,
    FOREIGN KEY (observation_id)
        REFERENCES service_observations(observation_id)
        ON DELETE CASCADE
)
""",
                """
        CREATE TABLE IF NOT EXISTS ml_workflow_results (
            observation_id INTEGER PRIMARY KEY,
            diagnosis TEXT NOT NULL,
            recovery_plan TEXT NOT NULL,
            execution_result TEXT NOT NULL,
            FOREIGN KEY (observation_id)
                REFERENCES service_observations(observation_id)
                ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS service_observations (
            observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            service_key TEXT NOT NULL,
            service TEXT NOT NULL,
            status TEXT NOT NULL
                CHECK (status IN ('healthy', 'unhealthy', 'unreachable')),
            is_reachable INTEGER NOT NULL
                CHECK (is_reachable IN (0, 1)),
            response_time_ms REAL
                CHECK (response_time_ms IS NULL OR response_time_ms >= 0),
            http_status INTEGER
                CHECK (
                    http_status IS NULL
                    OR (http_status >= 100 AND http_status <= 599)
                ),
            detail TEXT NOT NULL,
            received_at TEXT NOT NULL,
            FOREIGN KEY (device_id) REFERENCES devices(device_id),
            CHECK (
                (
                    status = 'unreachable'
                    AND is_reachable = 0
                    AND response_time_ms IS NULL
                    AND http_status IS NULL
                )
                OR (
                    status = 'unhealthy'
                    AND is_reachable = 1
                    AND response_time_ms IS NOT NULL
                    AND http_status IS NOT NULL
                )
                OR (
                    status = 'healthy'
                    AND is_reachable = 1
                    AND response_time_ms IS NOT NULL
                    AND http_status = 200
                )
            )
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS service_diagnoses (
            observation_id INTEGER PRIMARY KEY,
            health_status TEXT NOT NULL,
            severity TEXT NOT NULL,
            findings TEXT NOT NULL,
            alerts TEXT NOT NULL,
            FOREIGN KEY (observation_id)
                REFERENCES service_observations(observation_id)
                ON DELETE CASCADE
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS
            idx_service_observations_device_service_received
        ON service_observations(device_id, service_key, received_at)
        """,
    )

    with _connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        for statement in schema_statements:
            connection.execute(statement)


def save_submission(device_metrics, device_diagnosis, service_results):
    """Atomically save device metrics, diagnoses, and service observations."""
    if not isinstance(device_metrics, dict):
        raise ValueError("device_metrics must be a dictionary.")

    device_id = _require_non_empty_string(
        device_metrics.get("device_id"),
        "device_id",
    )
    hostname = _require_non_empty_string(
        device_metrics.get("hostname"),
        "hostname",
    )

    cpu = device_metrics.get("cpu_usage_percent")
    memory = device_metrics.get("memory_percent")
    _validate_percentage(cpu, "cpu_usage_percent")
    _validate_percentage(memory, "memory_percent")

    if "server_received_at" in device_metrics:
        timestamp_value = device_metrics["server_received_at"]
    elif "received_at" in device_metrics:
        timestamp_value = device_metrics["received_at"]
    else:
        timestamp_value = datetime.now(timezone.utc).isoformat()
    received_at = _normalize_timestamp(timestamp_value, "device received_at")

    validated_device_diagnosis = _validate_device_diagnosis(
        device_diagnosis
    )

    if not isinstance(service_results, list):
        raise ValueError("service_results must be a list.")
    validated_service_results = [
        _validate_service_result(result, received_at)
        for result in service_results
    ]

    initialize_database()

    with _connection() as connection:
        existing_device = connection.execute(
            "SELECT device_id FROM devices WHERE device_id = ?",
            (device_id,),
        ).fetchone()

        if existing_device is None:
            connection.execute(
                "INSERT INTO devices (device_id, hostname) VALUES (?, ?)",
                (device_id, hostname),
            )
        else:
            latest_metric = connection.execute(
                """
                SELECT received_at
                FROM device_metrics
                WHERE device_id = ?
                ORDER BY received_at DESC, metric_id DESC
                LIMIT 1
                """,
                (device_id,),
            ).fetchone()
            if (
                latest_metric is None
                or received_at >= latest_metric["received_at"]
            ):
                connection.execute(
                    "UPDATE devices SET hostname = ? WHERE device_id = ?",
                    (hostname, device_id),
                )

        cursor = connection.execute(
            """
            INSERT INTO device_metrics (
                device_id,
                cpu_usage_percent,
                memory_percent,
                received_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (device_id, cpu, memory, received_at),
        )
        metric_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO device_diagnoses (
                metric_id,
                fault_type,
                severity,
                detected_metrics,
                explanation
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                metric_id,
                validated_device_diagnosis["fault_type"],
                validated_device_diagnosis["severity"],
                validated_device_diagnosis["detected_metrics"],
                validated_device_diagnosis["explanation"],
            ),
        )

        observation_ids = []
        for service_result in validated_service_results:
            cursor = connection.execute(
                """
                INSERT INTO service_observations (
                    device_id,
                    service_key,
                    service,
                    status,
                    is_reachable,
                    response_time_ms,
                    http_status,
                    detail,
                    received_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    device_id,
                    service_result["service_key"],
                    service_result["service"],
                    service_result["status"],
                    int(service_result["is_reachable"]),
                    service_result["response_time_ms"],
                    service_result["http_status"],
                    service_result["detail"],
                    service_result["received_at"],
                ),
            )
            observation_id = cursor.lastrowid
            observation_ids.append(observation_id)

            connection.execute(
                """
                INSERT INTO service_diagnoses (
                    observation_id,
                    health_status,
                    severity,
                    findings,
                    alerts
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    observation_id,
                    service_result["health_status"],
                    service_result["severity"],
                    service_result["findings"],
                    service_result["alerts"],
                ),
            )
            connection.execute(
                """
                INSERT INTO service_recovery_results (
                observation_id,
                recovery_plan,
                execution_result
            )
            VALUES (?, ?, ?)
            """,
            (
                observation_id,
                service_result["recovery_plan"],
                service_result["execution_result"],
            ),
            )
            if service_result["ml_workflow"] is not None:
                ml_workflow = service_result["ml_workflow"]

                connection.execute(
                    """
                    INSERT INTO ml_workflow_results (
                        observation_id,
                        diagnosis,
                        recovery_plan,
                        execution_result
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        observation_id,
                        ml_workflow["diagnosis"],
                        ml_workflow["recovery_plan"],
                        ml_workflow["execution_result"],
                    ),
                )
    return {
        "metric_id": metric_id,
        "observation_ids": observation_ids,
    }


def _device_diagnosis_from_row(row):
    if row["diagnosis_metric_id"] is None:
        return None

    return {
        "fault_type": _decode_json(
            row["fault_type"],
            "device fault_type",
        ),
        "severity": row["device_severity"],
        "detected_metrics": _decode_json(
            row["detected_metrics"],
            "device detected_metrics",
        ),
        "explanation": row["explanation"],
    }



def _service_result_from_row(row):
    return {
        "service_key": row["service_key"],
        "service": row["service"],
        "status": row["status"],
        "is_reachable": bool(row["is_reachable"]),
        "response_time_ms": row["response_time_ms"],
        "http_status": row["http_status"],
        "detail": row["detail"],
        "diagnosis": {
            "service_key": row["service_key"],
            "service": row["service"],
            "health_status": row["health_status"],
            "severity": row["service_severity"],
            "findings": _decode_json(
                row["findings"],
                "service findings",
            ),
            "alerts": _decode_json(
                row["alerts"],
                "service alerts",
            ),
            "recovery_plan": (
                _decode_json(
                    row["recovery_plan"],
                    "service recovery plan",
                )
                if row["recovery_plan"] is not None
                else None
            ),
            "execution_result": (
                _decode_json(
                    row["execution_result"],
                    "service execution result",
                )
                if row["execution_result"] is not None
                else None
            ),
            "response_time_ms": row["response_time_ms"],
            "http_status": row["http_status"],
        },
        "server_received_at": row["received_at"],
    }

def get_latest_systems():
    """Return each device's latest metrics and latest result per service."""
    initialize_database()
    systems = {}

    with _connection() as connection:
        devices = connection.execute(
            "SELECT device_id, hostname FROM devices ORDER BY device_id"
        ).fetchall()

        for device in devices:
            device_id = device["device_id"]
            latest_metric = connection.execute(
                """
                SELECT
                    metrics.metric_id,
                    metrics.device_id,
                    metrics.cpu_usage_percent,
                    metrics.memory_percent,
                    metrics.received_at,
                    diagnoses.metric_id AS diagnosis_metric_id,
                    diagnoses.fault_type,
                    diagnoses.severity AS device_severity,
                    diagnoses.detected_metrics,
                    diagnoses.explanation
                FROM device_metrics AS metrics
                LEFT JOIN device_diagnoses AS diagnoses
                    ON diagnoses.metric_id = metrics.metric_id
                WHERE metrics.device_id = ?
                ORDER BY metrics.received_at DESC, metrics.metric_id DESC
                LIMIT 1
                """,
                (device_id,),
            ).fetchone()

            if latest_metric is None:
                continue

            systems[device_id] = {
                "device_id": device_id,
                "hostname": device["hostname"],
                "cpu_usage_percent": latest_metric["cpu_usage_percent"],
                "memory_percent": latest_metric["memory_percent"],
                "server_received_at": latest_metric["received_at"],
                "device_diagnosis": _device_diagnosis_from_row(latest_metric),
                "services": {},
            }

        service_rows = connection.execute(
            """
            SELECT
                observations.observation_id,
                observations.device_id,
                observations.service_key,
                observations.service,
                observations.status,
                observations.is_reachable,
                observations.response_time_ms,
                observations.http_status,
                observations.detail,
                observations.received_at,
                diagnoses.health_status,
                diagnoses.severity AS service_severity,
                diagnoses.findings,
                diagnoses.alerts,
                recovery.recovery_plan,
                recovery.execution_result
                FROM service_observations AS observations
                JOIN service_diagnoses AS diagnoses
                   ON diagnoses.observation_id = observations.observation_id
                LEFT JOIN service_recovery_results AS recovery
                   ON recovery.observation_id = observations.observation_id
            ORDER BY
                observations.device_id,
                observations.service_key,
                observations.received_at DESC,
                observations.observation_id DESC
            """
        ).fetchall()

        seen_services = set()
        for row in service_rows:
            device_id = row["device_id"]
            service_key = row["service_key"]
            identity = (device_id, service_key)
            if identity in seen_services:
                continue
            seen_services.add(identity)

            if device_id in systems:
                systems[device_id]["services"][service_key] = (
                    _service_result_from_row(row)
                )

    return systems


def get_device_history(device_id):
    """Return a device's metric and diagnosis history in chronological order."""
    device_id = _require_non_empty_string(device_id, "device_id")
    initialize_database()

    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT
                devices.hostname,
                metrics.metric_id,
                metrics.device_id,
                metrics.cpu_usage_percent,
                metrics.memory_percent,
                metrics.received_at,
                diagnoses.metric_id AS diagnosis_metric_id,
                diagnoses.fault_type,
                diagnoses.severity AS device_severity,
                diagnoses.detected_metrics,
                diagnoses.explanation
            FROM device_metrics AS metrics
            JOIN devices
                ON devices.device_id = metrics.device_id
            LEFT JOIN device_diagnoses AS diagnoses
                ON diagnoses.metric_id = metrics.metric_id
            WHERE metrics.device_id = ?
            ORDER BY metrics.received_at ASC, metrics.metric_id ASC
            """,
            (device_id,),
        ).fetchall()

    return [
        {
            "device_id": row["device_id"],
            "hostname": row["hostname"],
            "cpu_usage_percent": row["cpu_usage_percent"],
            "memory_percent": row["memory_percent"],
            "server_received_at": row["received_at"],
            "device_diagnosis": _device_diagnosis_from_row(row),
        }
        for row in rows
    ]


def get_service_history(device_id, service_key):
    """Return a service's observation and diagnosis history chronologically."""
    device_id = _require_non_empty_string(device_id, "device_id")
    service_key = _require_non_empty_string(service_key, "service_key")
    initialize_database()

    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT
                observations.observation_id,
                observations.device_id,
                observations.service_key,
                observations.service,
                observations.status,
                observations.is_reachable,
                observations.response_time_ms,
                observations.http_status,
                observations.detail,
                observations.received_at,
                diagnoses.health_status,
                diagnoses.severity AS service_severity,
                diagnoses.findings,
                diagnoses.alerts,
                recovery.recovery_plan,
                recovery.execution_result
                FROM service_observations AS observations
                JOIN service_diagnoses AS diagnoses
                   ON diagnoses.observation_id = observations.observation_id
                LEFT JOIN service_recovery_results AS recovery
                   ON recovery.observation_id = observations.observation_id
            WHERE observations.device_id = ?
                AND observations.service_key = ?
            ORDER BY
                observations.received_at ASC,
                observations.observation_id ASC
            """,
            (device_id, service_key),
        ).fetchall()

    return [_service_result_from_row(row) for row in rows]

def get_ml_workflow_history(device_id, service_key):
    """Return saved ML workflow results for a device service."""
    device_id = _require_non_empty_string(device_id, "device_id")
    service_key = _require_non_empty_string(service_key, "service_key")
    initialize_database()

    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT
                observations.observation_id,
                observations.device_id,
                observations.service_key,
                observations.service,
                observations.received_at,
                workflows.diagnosis,
                workflows.recovery_plan,
                workflows.execution_result
            FROM ml_workflow_results AS workflows
            JOIN service_observations AS observations
                ON observations.observation_id = workflows.observation_id
            WHERE observations.device_id = ?
                AND observations.service_key = ?
            ORDER BY
                observations.received_at ASC,
                observations.observation_id ASC
            """,
            (device_id, service_key),
        ).fetchall()

    return [
        {
            "observation_id": row["observation_id"],
            "device_id": row["device_id"],
            "service_key": row["service_key"],
            "service": row["service"],
            "server_received_at": row["received_at"],
            "diagnosis": _decode_json(
                row["diagnosis"], "ML diagnosis"
            ),
            "recovery_plan": _decode_json(
                row["recovery_plan"], "ML recovery plan"
            ),
            "execution_result": _decode_json(
                row["execution_result"], "ML execution result"
            ),
        }
        for row in rows
    ]


if __name__ == "__main__":
    initialize_database()
    print("SmartHeal SQLite database initialized at: {}".format(DATABASE_PATH))
