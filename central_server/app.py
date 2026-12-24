
import math
from datetime import datetime, timezone
from threading import Lock
from pathlib import Path

from flask import Flask, jsonify, request, render_template

from agents.orchestrator import SmartHealOrchestrator
from central_server.database import (
    get_latest_systems,
    get_device_history,
    get_ml_workflow_history,
    save_submission
)
from central_server.device_registry import authenticate_device


PROJECT_ROOT = Path(__file__).resolve().parent.parent

app = Flask(
    __name__,
    template_folder=str(PROJECT_ROOT / "templates"),
    static_folder=str(PROJECT_ROOT / "static")
)

orchestrator_lock = Lock()
smartheal_orchestrator = None


def validate_service_observation(observation):
    """Validate and normalize one service-health observation."""
    if not isinstance(observation, dict):
        raise ValueError("Observation must be a dictionary.")

    service_key = observation.get("service_key")
    if not isinstance(service_key, str) or not service_key.strip():
        raise ValueError("service_key must be a non-empty string.")

    service_name = observation.get("service")
    if not isinstance(service_name, str) or not service_name.strip():
        raise ValueError("service must be a non-empty string.")

    status = observation.get("status")
    if (
        not isinstance(status, str)
        or status not in {"healthy", "unhealthy", "unreachable"}
    ):
        raise ValueError(
            "status must be healthy, unhealthy, or unreachable."
        )

    is_reachable = observation.get("is_reachable")
    if not isinstance(is_reachable, bool):
        raise ValueError("is_reachable must be a Boolean value.")

    response_time_ms = observation.get("response_time_ms")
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
            is_finite_response_time = math.isfinite(response_time_ms)
        except OverflowError:
            is_finite_response_time = False

        if not is_finite_response_time:
            raise ValueError(
                "response_time_ms must be a non-negative finite number "
                "or None."
            )

    http_status = observation.get("http_status")
    if http_status is not None:
        if (
            isinstance(http_status, bool)
            or not isinstance(http_status, int)
            or not 100 <= http_status <= 599
        ):
            raise ValueError(
                "http_status must be a valid HTTP status code or None."
            )

    detail = observation.get("detail")
    if not isinstance(detail, str):
        raise ValueError("detail must be a string.")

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
                "healthy and unhealthy observations must have "
                "is_reachable=True, a valid response time, and an HTTP status."
            )

        if status == "healthy" and http_status != 200:
            raise ValueError(
                "healthy observations must have HTTP status 200."
            )

    return {
        "service_key": service_key.strip(),
        "service": service_name.strip(),
        "status": status,
        "is_reachable": is_reachable,
        "response_time_ms": response_time_ms,
        "http_status": http_status,
        "detail": detail,
    }


def get_orchestrator():
    """Create the shared orchestrator on its first valid diagnosis request."""
    global smartheal_orchestrator

    if smartheal_orchestrator is None:
        smartheal_orchestrator = SmartHealOrchestrator()

    return smartheal_orchestrator


def process_device_with_orchestrator(metrics):
    """Run one device-level diagnosis."""
    with orchestrator_lock:
        return get_orchestrator().process_device_metrics(metrics)


def process_service_with_orchestrator(observation):
    """Run one service diagnosis."""
    with orchestrator_lock:
        return get_orchestrator().process_service_observation(observation)


def process_ml_workflow_with_orchestrator(metrics):
    """Run FDD, recovery planning, and simulated execution."""
    with orchestrator_lock:
        return get_orchestrator().process_metrics(metrics)

def coordinate_service_results_with_orchestrator(service_results):
    """Prioritize service diagnoses using the Coordination Agent."""
    with orchestrator_lock:
        return get_orchestrator().coordinate_service_results(service_results)
# Dashboard homepage
@app.route("/", methods=["GET"])
def dashboard():
    return render_template("index.html")


# Server health check
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "server": "SmartHeal Central Server",
        "status": "healthy"
    }), 200


# Receive and process live device metrics
@app.route("/api/metrics", methods=["POST"])
def receive_metrics():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON data"}), 400

    device_id = data.get("device_id")
    hostname = data.get("hostname")
    cpu = data.get("cpu_usage_percent")
    memory = data.get("memory_percent")

    if not isinstance(device_id, str) or not device_id.strip():
        return jsonify({"error": "Valid device_id is required"}), 400

    if not isinstance(hostname, str) or not hostname.strip():
        return jsonify({"error": "Valid hostname is required"}), 400

    # Authenticate the device using its API token.
    token = request.headers.get("Authorization", "")

    if not token.startswith("Bearer "):
        return jsonify({"error": "Authentication required"}), 401

    token = token[7:].strip()

    if not token or not authenticate_device(device_id.strip(), token):
        return jsonify({"error": "Invalid device credentials"}), 401

    authenticated_device_id = device_id.strip()

    # Validate CPU and memory percentages.
    for name, value in [
        ("cpu_usage_percent", cpu),
        ("memory_percent", memory)
    ]:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 0 <= value <= 100
        ):
            return jsonify({"error": f"Invalid {name}"}), 400

    service_metrics = data.get("service_metrics", [])

    if not isinstance(service_metrics, list):
        return jsonify({
            "error": "service_metrics must be a list when provided"
        }), 400

    received_at = datetime.now(timezone.utc).isoformat()

    validation_errors = []
    valid_observations = []

    for index, observation in enumerate(service_metrics):
        try:
            valid_observations.append(
                validate_service_observation(observation)
            )
        except ValueError as error:
            validation_errors.append({
                "index": index,
                "error": str(error),
            })

    # Device-level diagnosis.
    try:
        device_diagnosis = process_device_with_orchestrator({
            "cpu_usage_percent": cpu,
            "memory_percent": memory,
        })

    except FileNotFoundError as error:
        return jsonify({
            "error": "The SmartHeal model is unavailable: {}".format(error)
        }), 503

    except ValueError as error:
        return jsonify({
            "error": "Unable to process device diagnosis: {}".format(error)
        }), 422

    except Exception:
        return jsonify({
            "error": "Unexpected error while processing device diagnosis."
        }), 500

    # Service-level diagnosis and ML recovery workflow.
    service_results = []

    for observation in valid_observations:
        try:
            # Specialist service diagnosis.
            diagnosis = process_service_with_orchestrator(observation)

            # ML fault detection, recovery planning,
            # and simulated execution.
            ml_workflow = process_ml_workflow_with_orchestrator({
                "cpu_usage_percent": cpu,
                "memory_percent": memory,
                "response_time_ms": observation["response_time_ms"],
                "is_reachable": observation["is_reachable"],
            })

        except FileNotFoundError as error:
            return jsonify({
                "error": "The SmartHeal model is unavailable: {}".format(
                    error
                ),
                "service_key": observation["service_key"],
            }), 503

        except ValueError as error:
            return jsonify({
                "error": "Unable to process service workflow: {}".format(
                    error
                ),
                "service_key": observation["service_key"],
            }), 422

        except Exception:
            return jsonify({
                "error": "Unexpected error while processing service workflow."
            }), 500

        service_results.append({
            "service_key": observation["service_key"],
            "service": observation["service"],
            "status": observation["status"],
            "is_reachable": observation["is_reachable"],
            "response_time_ms": observation["response_time_ms"],
            "http_status": observation["http_status"],
            "detail": observation["detail"],
            "diagnosis": diagnosis,
            "ml_workflow": ml_workflow,
            "server_received_at": received_at,
        })
# Coordinate and prioritize all service diagnoses.
       # Coordinate and prioritize all service diagnoses.
    try:
        service_coordination = coordinate_service_results_with_orchestrator(
            service_results
        )
    except Exception:
        app.logger.exception("Failed to coordinate service results")
        return jsonify({
            "error": "Unable to coordinate service results."
        }), 500
    # Save metrics and diagnoses to SQLite.
    try:
        save_submission(
            {
                "device_id": authenticated_device_id,
                "hostname": hostname.strip(),
                "cpu_usage_percent": cpu,
                "memory_percent": memory,
                "server_received_at": received_at,
            },
            device_diagnosis,
            service_results,
        )

    except Exception:
        app.logger.exception("Failed to persist metrics")
        return jsonify({
            "error": "Unable to persist metrics."
        }), 500
    return jsonify({
        "message": "Metrics received successfully",
        "device_id": authenticated_device_id,
        "server_received_at": received_at,
        "device_diagnosis": device_diagnosis,
        "service_results": service_results,
        "service_coordination": service_coordination,
        "validation_errors": validation_errors,
    }), 200


# Return the latest information for all registered systems.
@app.route("/api/systems", methods=["GET"])
def get_systems():
    try:
        systems = get_latest_systems()

    except Exception:
        return jsonify({
            "error": "Unable to retrieve system information."
        }), 500

    records = list(systems.values())

    return jsonify({
        "total_systems": len(records),
        "systems": records
    }), 200


# Return historical CPU, memory and diagnosis data for one device.
@app.route("/api/history/<device_id>", methods=["GET"])
def get_device_history_api(device_id):
    try:
        history = get_device_history(device_id)

        return jsonify({
            "device_id": device_id,
            "total_records": len(history),
            "history": history
        }), 200

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception:
        return jsonify({
            "error": "Unable to retrieve device history."
        }), 500
    
# Return ML diagnosis, recovery plan and execution history for one service.
@app.route(
    "/api/ml-workflow/<device_id>/<service_key>",
    methods=["GET"]
)
def get_ml_workflow_history_api(device_id, service_key):
    try:
        history = get_ml_workflow_history(device_id, service_key)

        return jsonify({
            "device_id": device_id,
            "service_key": service_key,
            "total_records": len(history),
            "history": history
        }), 200

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception:
        app.logger.exception("Failed to retrieve ML workflow history")
        return jsonify({
            "error": "Unable to retrieve ML workflow history."
        }), 500



if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
