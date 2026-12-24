from pprint import pprint


class RecoveryExecutionAgent:
    """Safely simulate approved recovery plans without changing the system."""

    VALID_FAULT_TYPES = {
        "normal",
        "high_cpu",
        "high_memory",
        "high_latency",
        "service_down",
        "unhealthy",
}

    REQUIRED_FIELDS = (
        "fault_type",
        "severity",
        "proposed_actions",
        "requires_human_approval",
        "recovery_mode",
        "planning_reason",
    )

    def execute_plan(self, recovery_plan):
        """Validate a recovery plan and return a simulated execution result."""
        if not isinstance(recovery_plan, dict):
            raise ValueError("Recovery plan must be a dictionary.")

        for field in self.REQUIRED_FIELDS:
            if field not in recovery_plan:
                raise ValueError(
                    "Recovery plan is missing required field: {}.".format(
                        field
                    )
                )

        fault_type = recovery_plan["fault_type"]
        if (
            not isinstance(fault_type, str)
            or fault_type not in self.VALID_FAULT_TYPES
        ):
            raise ValueError(
                "fault_type must be one of: {}.".format(
                    ", ".join(sorted(self.VALID_FAULT_TYPES))
                )
            )

        severity = recovery_plan["severity"]
        if not isinstance(severity, str) or not severity.strip():
            raise ValueError("severity must be a non-empty string.")
        recovery_mode = recovery_plan["recovery_mode"]

        valid_recovery_modes = {
            "no_action",
            "autonomous_simulation",
            "human_approval",
        }

        if (
            not isinstance(recovery_mode, str)
            or recovery_mode not in valid_recovery_modes
        ):
            raise ValueError("Invalid recovery_mode.")
        proposed_actions = recovery_plan["proposed_actions"]
        if (
            not isinstance(proposed_actions, list)
            or not all(
                isinstance(action, str) and action.strip()
                for action in proposed_actions
            )
        ):
            raise ValueError(
                "proposed_actions must be a list of non-empty strings."
            )

        requires_human_approval = recovery_plan[
            "requires_human_approval"
        ]
        if not isinstance(requires_human_approval, bool):
            raise ValueError(
                "requires_human_approval must be a Boolean value."
            )
                # Critical and service-down faults must always require approval.
        if (
            fault_type in {"service_down", "unhealthy"}
            or severity.lower() in {"critical", "unknown"}
           ) and not requires_human_approval:
            raise ValueError(
                "This fault requires human approval."
            )

        # Recovery mode must agree with the approval decision.
        if requires_human_approval and recovery_mode != "human_approval":
            raise ValueError(
                "Recovery mode must be human_approval."
            )

        if not requires_human_approval and recovery_mode == "human_approval":
            raise ValueError(
                "Approval flag and recovery mode do not match."
            )
                # Normal diagnoses must never trigger recovery.
        if fault_type == "normal" and recovery_mode != "no_action":
            raise ValueError(
                "Normal diagnosis must use no_action mode."
            )

        # Non-normal faults must not use no_action mode.
        if fault_type != "normal" and recovery_mode == "no_action":
            raise ValueError(
                "Fault diagnoses cannot use no_action mode."
            )

        # Autonomous simulation cannot require human approval.
        if (
            recovery_mode == "autonomous_simulation"
            and requires_human_approval
        ):
            raise ValueError(
                "Autonomous simulation cannot bypass human approval."
            )
        planning_reason = recovery_plan["planning_reason"]
        if not isinstance(planning_reason, str) or not planning_reason.strip():
            raise ValueError("planning_reason must be a non-empty string.")

        verification = {
            "simulated": True,
            "message": (
                "This is a simulated result, not proof that the system "
                "recovered."
            ),
        }

        if requires_human_approval:
            return {
                "status": "awaiting_approval",
                "fault_type": fault_type,
                "message": (
                    "Administrator approval is required before any recovery "
                    "action can be considered."
                ),
                "simulated_actions": [],
                "verification": verification,
            }

        if fault_type == "normal":
            return {
                "status": "no_action_required",
                "fault_type": fault_type,
                "message": "The diagnosis is normal; no recovery is required.",
                "simulated_actions": [],
                "verification": verification,
            }

        # Record proposed actions as simulated; do not perform real operations.
        return {
            "status": "simulated_success",
            "fault_type": fault_type,
            "message": "Recovery actions were simulated only.",
            "simulated_actions": list(proposed_actions),
            "verification": verification,
        }


if __name__ == "__main__":
    # Example plans cover each supported diagnosis without real recovery.
    test_plans = [
        {
            "fault_type": "normal",
            "severity": "none",
            "proposed_actions": [],
            "requires_human_approval": False,
            "recovery_mode": "no_action",
            "planning_reason": "No recovery is required for a normal diagnosis.",
        },
        {
            "fault_type": "high_cpu",
            "severity": "high",
            "proposed_actions": [
                "Investigate resource-heavy processes.",
                "Consider a controlled service restart after review.",
            ],
            "requires_human_approval": False,
            "recovery_mode": "autonomous_simulation",
            "planning_reason": "Confidence meets the configured threshold.",
        },
        {
            "fault_type": "high_memory",
            "severity": "high",
            "proposed_actions": [
                "Investigate memory-consuming processes.",
                "Consider safe memory reclamation after review.",
            ],
            "requires_human_approval": False,
            "recovery_mode": "autonomous_simulation",
            "planning_reason": "Confidence meets the configured threshold.",
        },
        {
            "fault_type": "high_latency",
            "severity": "medium",
            "proposed_actions": [
                "Investigate network latency.",
                "Review service dependencies.",
                "Investigate response delays.",
            ],
            "requires_human_approval": False,
            "recovery_mode": "autonomous_simulation",
            "planning_reason": "Confidence meets the configured threshold.",
        },
        {
            "fault_type": "service_down",
            "severity": "critical",
            "proposed_actions": [
                "Check service availability.",
                "Propose a controlled service restart after review.",
            ],
            "requires_human_approval": True,
            "recovery_mode": "human_approval",
            "planning_reason": "A service-down diagnosis requires approval.",
        },
    ]

    execution_agent = RecoveryExecutionAgent()
    for test_plan in test_plans:
        print("\nPlan:")
        pprint(test_plan)
        print("Result:")
        pprint(execution_agent.execute_plan(test_plan))
