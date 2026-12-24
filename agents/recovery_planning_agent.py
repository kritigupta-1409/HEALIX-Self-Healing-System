import math
from pprint import pprint


class RecoveryPlanningAgent:
    """Create recovery recommendations from a fault diagnosis."""

    FAULT_ACTIONS = {
        "normal": [],
        "high_cpu": [
            "Investigate resource-heavy processes.",
            "Consider a controlled service restart after review.",
        ],
        "high_memory": [
            "Investigate memory-consuming processes.",
            "Consider safe memory reclamation after review.",
        ],
        "high_latency": [
            "Investigate network latency.",
            "Review service dependencies.",
            "Investigate response delays.",
        ],
        "service_down": [
            "Check service availability.",
            "Propose a controlled service restart after review.",
        ],
        "unhealthy": [
            "Investigate the HTTP error and service logs.",
            "Check service health before proposing recovery.",
        ],
    }

    VALID_SEVERITIES = {
        "none",
        "low",
        "medium",
        "high",
        "critical",
        "unknown",
    }

    def __init__(self, confidence_threshold=80):
        """Set the minimum confidence for recommendations without approval."""
        if (
            isinstance(confidence_threshold, bool)
            or not isinstance(confidence_threshold, (int, float))
            or not math.isfinite(confidence_threshold)
            or not 0 <= confidence_threshold <= 100
        ):
            raise ValueError(
                "confidence_threshold must be a number between 0 and 100."
            )

        self.confidence_threshold = float(confidence_threshold)

    def create_plan(self, diagnosis):
        """Return a structured, non-executing plan for an FDD diagnosis."""
        if not isinstance(diagnosis, dict):
            raise ValueError("Diagnosis must be a dictionary.")

        required_fields = (
            "fault_type",
            "severity",
            "confidence_percent",
        )
        for field in required_fields:
            if field not in diagnosis:
                raise ValueError(
                    "Diagnosis is missing required field: {}.".format(field)
                )

        fault_type = diagnosis["fault_type"]
        if (
            not isinstance(fault_type, str)
            or fault_type not in self.FAULT_ACTIONS
        ):
            raise ValueError(
                "fault_type must be one of: {}.".format(
                    ", ".join(self.FAULT_ACTIONS)
                )
            )

        severity = diagnosis["severity"]
        if (
            not isinstance(severity, str)
            or severity.lower() not in self.VALID_SEVERITIES
        ):
            raise ValueError(
                "severity must be one of: {}.".format(
                    ", ".join(sorted(self.VALID_SEVERITIES))
                )
            )
        severity = severity.lower()

        confidence = diagnosis["confidence_percent"]
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 100
        ):
            raise ValueError(
                "confidence_percent must be a number between 0 and 100."
            )

        proposed_actions = list(self.FAULT_ACTIONS[fault_type])
        requires_human_approval = (
            fault_type in {"service_down", "unhealthy"}
            or severity in {"critical", "unknown"}
            or confidence < self.confidence_threshold
)

        if fault_type in {"service_down", "unhealthy"}:
            planning_reason = (
                "A service-down or unhealthy diagnosis always requires "
                "human approval; the actions are recommendations only."
            )
        elif severity == "critical":
            planning_reason = (
                "Critical severity always requires human approval; "
                "the actions are recommendations only."
            )
        elif severity == "unknown":
            planning_reason = (
                "Unknown severity always requires human approval before "
                "acting on the proposed plan."
            )
        elif confidence < self.confidence_threshold:
            planning_reason = (
                "Confidence is below the configured {:.1f}% threshold; "
                "human approval is required before acting.".format(
                    self.confidence_threshold
                )
            )
        elif fault_type == "normal":
            planning_reason = "No recovery is required for a normal diagnosis."
        else:
            planning_reason = (
                "Confidence meets the configured {:.1f}% threshold and "
                "severity is not critical; the plan can be recommended "
                "without human approval. No actions are executed.".format(
                    self.confidence_threshold
                )
            )

        if fault_type == "normal":
            recovery_mode = "no_action"
        elif requires_human_approval:
            recovery_mode = "human_approval"
        else:
            recovery_mode = "autonomous_simulation"

        return {
            "fault_type": fault_type,
            "severity": severity,
            "proposed_actions": proposed_actions,
            "requires_human_approval": requires_human_approval,
            "recovery_mode": recovery_mode,
            "planning_reason": planning_reason,
        }
    def create_service_plan(self, diagnosis):
        """Create a conservative plan from rule-based service health findings."""
        if not isinstance(diagnosis, dict):
            raise ValueError("Service diagnosis must be a dictionary.")

        health_status = diagnosis.get("health_status")
        severity = diagnosis.get("severity")
        findings = diagnosis.get("findings")

        if health_status not in {"healthy", "unhealthy", "unreachable"}:
            raise ValueError("Invalid service health status.")

        if not isinstance(findings, list):
            raise ValueError("Service findings must be a list.")

        if severity not in self.VALID_SEVERITIES:
            raise ValueError("Invalid service severity.")

        if health_status == "unreachable":
            fault_type = "service_down"
        elif health_status == "unhealthy":
            fault_type = "unhealthy"
        elif "high_latency" in findings:
            fault_type = "high_latency"
        else:
            fault_type = "normal"

        requires_human_approval = fault_type != "normal"

        if fault_type == "normal":
            recovery_mode = "no_action"
            planning_reason = (
                "The service is healthy; no recovery action is required."
            )
        else:
            recovery_mode = "human_approval"
            planning_reason = (
                "This is a rule-based service health finding. "
                "Human approval is required before considering any "
                "recovery action."
            )

        return {
            "fault_type": fault_type,
            "severity": severity,
            "proposed_actions": list(self.FAULT_ACTIONS[fault_type]),
            "requires_human_approval": requires_human_approval,
            "recovery_mode": recovery_mode,
            "planning_reason": planning_reason,
        }

if __name__ == "__main__":
    # Example FDD results for each supported fault category.
    test_diagnoses = [
        {
            "fault_type": "normal",
            "severity": "none",
            "confidence_percent": 96.0,
        },
        {
            "fault_type": "high_cpu",
            "severity": "high",
            "confidence_percent": 88.0,
        },
        {
            "fault_type": "high_memory",
            "severity": "high",
            "confidence_percent": 84.0,
        },
        {
            "fault_type": "high_latency",
            "severity": "medium",
            "confidence_percent": 82.0,
        },
        {
            "fault_type": "service_down",
            "severity": "critical",
            "confidence_percent": 99.0,
        },
    ]

    planning_agent = RecoveryPlanningAgent()
    for test_diagnosis in test_diagnoses:
        print("\nDiagnosis:")
        pprint(test_diagnosis)
        print("Proposed plan:")
        pprint(planning_agent.create_plan(test_diagnosis))
