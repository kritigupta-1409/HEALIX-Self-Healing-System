class CoordinationAgent:
    """Prioritize a batch of service diagnoses by fault severity."""

    SEVERITY_PRIORITY = {
        "critical": 0,
        "high": 1,
        "medium": 2,
        "low": 3,
        "none": 4,
    }
        # Simulated service dependency model.
    # Each service maps to the services it depends on.
    DEPENDENCIES = {
        "api_gateway": [
            "auth_service",
            "notification_service",
        ],
        "auth_service": [
            "database_service",
        ],
        "notification_service": [
            "database_service",
        ],
        "database_service": [],
    }
    def get_affected_services(self, failed_service):
        """Find all services affected by a failed service."""

        affected = set()
        changed = True

        while changed:
            changed = False

            for service, dependencies in self.DEPENDENCIES.items():
                if (
                    service not in affected
                    and service not in {failed_service}
                    and any(
                        dependency == failed_service
                        or dependency in affected
                        for dependency in dependencies
                    )
                ):
                    affected.add(service)
                    changed = True

        return sorted(affected)
    def identify_concurrent_groups(self, failed_services):
        """Group independent faults for concurrent handling."""

        failed_services = set(failed_services)
        remaining = set(failed_services)
        groups = []

        while remaining:
            current_group = []

            for service in sorted(remaining):
                dependencies = self.DEPENDENCIES.get(service, [])

                if not any(
                    dependency in remaining
                    for dependency in dependencies
                ):
                    current_group.append(service)

            if not current_group:
                raise ValueError(
                    "Circular dependency detected in service graph."
                )

            groups.append(current_group)
            remaining.difference_update(current_group)

        return groups
    def coordinate(self, service_results):
        """Return service results ordered from highest to lowest priority."""

        if not isinstance(service_results, list):
            raise ValueError("Service results must be provided as a list.")

        prioritized = []
        severity_counts = {
            severity: 0 for severity in self.SEVERITY_PRIORITY
        }
        severity_counts["unknown"] = 0

        for index, result in enumerate(service_results):
            if not isinstance(result, dict):
                raise ValueError(
                    "Every service result must be a dictionary."
                )

            service_key = result.get("service_key")
            diagnosis = result.get("diagnosis")

            if not isinstance(service_key, str) or not service_key.strip():
                raise ValueError(
                    "Every service result must have a valid service_key."
                )

            if not isinstance(diagnosis, dict):
                raise ValueError(
                    "Every service result must contain a diagnosis dictionary."
                )

            severity = diagnosis.get("severity")

            if not isinstance(severity, str) or not severity.strip():
                raise ValueError(
                    "Every service diagnosis must have a valid severity."
                )

            severity = severity.strip().lower()

            if severity not in self.SEVERITY_PRIORITY:
                severity = "unknown"

            severity_counts[severity] += 1

            affected_services = []

            if severity != "none":
                affected_services = self.get_affected_services(
                    service_key
                )

            prioritized.append({
                "service_key": service_key,
                "severity": severity,
                "priority_rank": self.SEVERITY_PRIORITY.get(
                    severity, len(self.SEVERITY_PRIORITY)
                ) + 1,
                "affected_services": affected_services,
                "dependency_impact_count": len(affected_services),
                "original_order": index,
                "service_result": result,
            })
        prioritized.sort(
            key=lambda item: (
                self.SEVERITY_PRIORITY.get(
                    item["severity"], len(self.SEVERITY_PRIORITY)
                ),
                -item["dependency_impact_count"],
                item["original_order"],
            )
        )
        failed_services = [
            item["service_key"]
            for item in prioritized
            if item["severity"] != "none"
        ]

        concurrent_groups = self.identify_concurrent_groups(
            failed_services
        )

        for item in prioritized:
            item.pop("original_order")

        return {
            "prioritized_services": prioritized,
            "severity_counts": severity_counts,
            "total_services": len(prioritized),
            "concurrent_groups": concurrent_groups,
            "coordination_status": "prioritized",
        }
