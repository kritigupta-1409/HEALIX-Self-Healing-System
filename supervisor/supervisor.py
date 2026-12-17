import signal
import subprocess
import sys
import time

import requests

from shared.service_config import PROJECT_ROOT, SERVICES


class ServiceSupervisor:
    """Start, monitor, stop, and manually restart the configured services."""

    def __init__(self):
        # Store each process so the supervisor can check or stop it later.
        self.processes = {}

    def find_service(self, service_key):
        """Return a service configuration by its short key, or None."""
        for service in SERVICES:
            if service["key"] == service_key:
                return service
        return None

    def start_service(self, service):
        """Start one service as a separate process."""
        service_key = service["key"]
        existing_process = self.processes.get(service_key)

        if existing_process is not None and existing_process.poll() is None:
            print("{} is already running.".format(service["name"]))
            return

        # Remove a saved process handle if that process has already exited.
        self.processes.pop(service_key, None)

        script_path = service["script"]
        if not script_path.is_file():
            raise FileNotFoundError(
                "Service entry point was not found: {}".format(script_path)
            )

        # A separate Windows process group allows Ctrl+Break to request shutdown.
        process_group_flag = getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        process = subprocess.Popen(
            [sys.executable, str(script_path)],
            cwd=str(PROJECT_ROOT),
            stdin=subprocess.DEVNULL,
            creationflags=process_group_flag,
        )
        self.processes[service_key] = process
        print(
            "Started {} (PID {}).".format(service["name"], process.pid)
        )

    def start_all(self):
        """Start every configured service."""
        for service in SERVICES:
            self.start_service(service)

    def check_service(self, service):
        """Return a status label and detail for one managed service."""
        process = self.processes.get(service["key"])
        if process is None:
            return "NOT_STARTED", "not started by this supervisor"

        exit_code = process.poll()
        if exit_code is not None:
            return "PROCESS_FAILURE", "process exited with code {}".format(
                exit_code
            )

        try:
            response = requests.get(service["health_url"], timeout=2)
        except requests.RequestException as error:
            # Check again in case the process exited while the request was made.
            exit_code = process.poll()
            if exit_code is not None:
                return "PROCESS_FAILURE", "process exited with code {}".format(
                    exit_code
                )
            return "HEALTH_CHECK_FAILURE", "request failed: {}".format(error)

        exit_code = process.poll()
        if exit_code is not None:
            return "PROCESS_FAILURE", "process exited with code {}".format(
                exit_code
            )

        if response.status_code != 200:
            return (
                "HEALTH_CHECK_FAILURE",
                "health endpoint returned HTTP {}".format(response.status_code),
            )

        try:
            health_data = response.json()
        except ValueError:
            return "HEALTH_CHECK_FAILURE", "response was not valid JSON"

        if not isinstance(health_data, dict):
            return "HEALTH_CHECK_FAILURE", "response JSON was not an object"

        expected_values = {
            "service": service["name"],
            "status": "healthy",
            "port": service["port"],
        }
        for field, expected_value in expected_values.items():
            if health_data.get(field) != expected_value:
                return (
                    "HEALTH_CHECK_FAILURE",
                    "unexpected {!r} value in health response".format(field),
                )

        return "HEALTHY", "health endpoint returned HTTP 200"

    def show_status(self):
        """Check and display each configured service."""
        for service in SERVICES:
            status, detail = self.check_service(service)
            print("{}: {} - {}".format(service["name"], status, detail))

    def monitor_until_interrupted(self, interval_seconds=5):
        """Repeat health checks until the user presses Ctrl+C."""
        print(
            "Monitoring every {} seconds. Press Ctrl+C to return to the menu."
            .format(interval_seconds)
        )
        try:
            while True:
                self.show_status()
                time.sleep(interval_seconds)
        except KeyboardInterrupt:
            print("\nMonitoring stopped; services remain running.")

    def stop_service(self, service):
        """Request a service shutdown, then force-stop it only if necessary."""
        service_key = service["key"]
        process = self.processes.get(service_key)
        if process is None:
            print("{} is not managed by this supervisor.".format(service["name"]))
            return

        if process.poll() is not None:
            self.processes.pop(service_key, None)
            print("{} had already exited.".format(service["name"]))
            return

        try:
            if sys.platform == "win32":
                # The process group lets Windows deliver a shutdown signal first.
                process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                process.terminate()
        except OSError:
            # Fall back to terminate if the graceful signal could not be sent.
            if process.poll() is None:
                process.terminate()

        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            if process.poll() is None:
                print(
                    "{} did not stop in time; forcing it to stop.".format(
                        service["name"]
                    )
                )
                process.kill()
                process.wait()

        self.processes.pop(service_key, None)
        print("Stopped {}.".format(service["name"]))

    def stop_all(self):
        """Stop all managed services."""
        for service in reversed(SERVICES):
            if service["key"] in self.processes:
                self.stop_service(service)

    def restart_service(self, service):
        """Manually restart one service by stopping it and starting it again."""
        self.stop_service(service)
        self.start_service(service)


def print_help():
    """Display the commands supported by the interactive supervisor."""
    print("Commands:")
    print("  start                 Start all services")
    print("  status                Check each service once")
    print("  monitor               Repeat checks until Ctrl+C")
    print("  restart <service-key> Restart one service")
    print("  stop <service-key>    Stop one service")
    print("  stop all              Stop all services")
    print("  help                  Show these commands")
    print("  quit                  Stop services and exit")
    print("Service keys: {}".format(", ".join(
        service["key"] for service in SERVICES
    )))


def main():
    """Run the interactive command loop and clean up on exit."""
    supervisor = ServiceSupervisor()
    print("SmartHeal Service Supervisor")
    print_help()

    try:
        while True:
            command_parts = input("supervisor> ").strip().split(maxsplit=1)
            if not command_parts:
                continue

            command = command_parts[0].lower()
            argument = command_parts[1].lower() if len(command_parts) > 1 else ""

            if command == "start" and not argument:
                supervisor.start_all()
            elif command == "status" and not argument:
                supervisor.show_status()
            elif command == "monitor" and not argument:
                supervisor.monitor_until_interrupted()
            elif command == "restart" and argument:
                service = supervisor.find_service(argument)
                if service is None:
                    print("Unknown service key: {}".format(argument))
                else:
                    supervisor.restart_service(service)
            elif command == "stop" and argument == "all":
                supervisor.stop_all()
            elif command == "stop" and argument:
                service = supervisor.find_service(argument)
                if service is None:
                    print("Unknown service key: {}".format(argument))
                else:
                    supervisor.stop_service(service)
            elif command == "help" and not argument:
                print_help()
            elif command == "quit" and not argument:
                break
            else:
                print("Unrecognized command. Type 'help' to see valid commands.")
    finally:
        # Make sure managed child processes are not left running on exit.
        supervisor.stop_all()


if __name__ == "__main__":
    main()
