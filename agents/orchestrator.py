from pprint import pprint

from agents.device_health_agent import DeviceHealthAgent
from agents.fdd_agent import FaultDetectionAgent
from agents.recovery_execution_agent import RecoveryExecutionAgent
from agents.recovery_planning_agent import RecoveryPlanningAgent
from agents.service_health_agent import ServiceHealthAgent
from agents.coordination_agent import CoordinationAgent

class SmartHealOrchestrator:
    """Pass metrics through SmartHeal's diagnosis, planning, and execution agents."""

    def __init__(self):
        # Initialize each existing agent once and reuse it for every workflow.
        self.device_health_agent = DeviceHealthAgent()
        self.service_health_agent = ServiceHealthAgent()
        self.fdd_agent = FaultDetectionAgent()
        self.recovery_planning_agent = RecoveryPlanningAgent()
        self.recovery_execution_agent = RecoveryExecutionAgent()
        self.coordination_agent = CoordinationAgent()
    def process_device_metrics(self, metrics):
        """Return a device-level diagnosis without starting recovery planning."""
        try:
            return self.device_health_agent.diagnose(metrics)
        except ValueError as error:
            raise ValueError(
                "The Device Health Agent could not process the device metrics: "
                "{}".format(error)
            ) from error

    def process_service_observation(self, observation):
        """Run service observations through diagnosis, planning, and execution."""
        diagnosis = self.service_health_agent.diagnose(observation)

        recovery_plan = self.recovery_planning_agent.create_service_plan(
            diagnosis
        )

        execution_result = self.recovery_execution_agent.execute_plan(
            recovery_plan
        )

        return {
            **diagnosis,
            "recovery_plan": recovery_plan,
            "execution_result": execution_result,
        }
        def process_service_observation(self, observation):
         """Run service observations through diagnosis, planning, and execution."""
         diagnosis = self.service_health_agent.diagnose(observation)
         recovery_plan = self.recovery_planning_agent.create_service_plan(
            diagnosis
        )

        execution_result = self.recovery_execution_agent.execute_plan(
            recovery_plan
        )

        return {
            **diagnosis,
            "recovery_plan": recovery_plan,
            "execution_result": execution_result,
        }

    def process_metrics(self, metrics):
        """Run metrics through all three agents and return their results."""
        if not isinstance(metrics, dict):
            raise ValueError("System metrics must be provided as a dictionary.")

        try:
            diagnosis = self.fdd_agent.diagnose(metrics)
        except ValueError as error:
            raise ValueError(
                "The FDD Agent could not process the system metrics: "
                "{}".format(error)
            ) from error

        recovery_plan = self.recovery_planning_agent.create_plan(diagnosis)
        execution_result = self.recovery_execution_agent.execute_plan(
            recovery_plan
        )

        return {
            "diagnosis": diagnosis,
            "recovery_plan": recovery_plan,
            "execution_result": execution_result,
        }

    def coordinate_service_results(self, service_results):
        return self.coordination_agent.coordinate(service_results)


if __name__ == "__main__":
    # Example inputs cover all five fault categories.
    test_scenarios = [
        {
            "name": "Normal",
            "metrics": {
                "cpu_usage_percent": 20.0,
                "memory_percent": 40.0,
                "response_time_ms": 100.0,
                "is_reachable": True,
            },
        },
        {
            "name": "High CPU",
            "metrics": {
                "cpu_usage_percent": 96.0,
                "memory_percent": 55.0,
                "response_time_ms": 120.0,
                "is_reachable": True,
            },
        },
        {
            "name": "High Memory",
            "metrics": {
                "cpu_usage_percent": 30.0,
                "memory_percent": 95.0,
                "response_time_ms": 120.0,
                "is_reachable": True,
            },
        },
        {
            "name": "High Latency",
            "metrics": {
                "cpu_usage_percent": 30.0,
                "memory_percent": 45.0,
                "response_time_ms": 1500.0,
                "is_reachable": True,
            },
        },
        {
            "name": "Service Down",
            "metrics": {
                "cpu_usage_percent": 35.0,
                "memory_percent": 50.0,
                "response_time_ms": None,
                "is_reachable": False,
            },
        },
    ]

    orchestrator = SmartHealOrchestrator()

    # Device-level checks are separate from service-level FDD workflows.
    device_test_scenarios = [
        {
            "name": "Device Normal",
            "metrics": {
                "cpu_usage_percent": 45.0,
                "memory_percent": 60.0,
            },
            "expected_faults": ["normal"],
        },
        {
            "name": "Device High CPU",
            "metrics": {
                "cpu_usage_percent": 95.0,
                "memory_percent": 60.0,
            },
            "expected_faults": ["high_cpu"],
        },
        {
            "name": "Device High Memory",
            "metrics": {
                "cpu_usage_percent": 60.0,
                "memory_percent": 95.0,
            },
            "expected_faults": ["high_memory"],
        },
        {
            "name": "Device High CPU and Memory",
            "metrics": {
                "cpu_usage_percent": 95.0,
                "memory_percent": 96.0,
            },
            "expected_faults": ["high_cpu", "high_memory"],
        },
    ]

    for scenario in device_test_scenarios:
        print("\nDevice scenario: {}".format(scenario["name"]))
        device_diagnosis = orchestrator.process_device_metrics(
            scenario["metrics"]
        )
        assert (
            device_diagnosis["fault_type"]
            == scenario["expected_faults"]
        )
        pprint(device_diagnosis)

    service_test_scenarios = [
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
            "High-latency service",
            {
                "service_key": "api_gateway",
                "service": "API Gateway",
                "status": "healthy",
                "is_reachable": True,
                "response_time_ms": 1500.0,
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

    for name, observation, expected_findings in service_test_scenarios:
        print("\nService scenario: {}".format(name))
        service_diagnosis = orchestrator.process_service_observation(
            observation
        )
        assert service_diagnosis["findings"] == expected_findings
        pprint(service_diagnosis)

    # Preserve the service-level FDD, planning, and simulated execution tests.
    for scenario in test_scenarios:
        print("\nScenario: {}".format(scenario["name"]))
        workflow_output = orchestrator.process_metrics(scenario["metrics"])
        pprint(workflow_output)
   