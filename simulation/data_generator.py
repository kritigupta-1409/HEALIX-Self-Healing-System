import csv
import random
from collections import Counter
from pathlib import Path


RANDOM_SEED = 2026
RECORDS_PER_CATEGORY = 200
FAULT_TYPES = [
    "normal",
    "high_cpu",
    "high_memory",
    "high_latency",
    "service_down",
]

FIELD_NAMES = [
    "cpu_usage_percent",
    "memory_percent",
    "response_time_ms",
    "http_status",
    "is_reachable",
    "fault_type",
]


def create_record(rng, fault_type):
    """Create one synthetic metrics record for the requested category."""
    if fault_type == "normal":
        cpu_usage = round(rng.triangular(8, 75, 38), 2)
        memory_usage = round(rng.triangular(25, 82, 55), 2)
        response_time = round(rng.triangular(20, 500, 100), 2)
        http_status = 200
        is_reachable = True
    elif fault_type == "high_cpu":
        cpu_usage = round(rng.triangular(65, 99, 88), 2)
        memory_usage = round(rng.triangular(25, 88, 55), 2)
        response_time = rng.triangular(30, 550, 120)
        if rng.random() < 0.65:
            response_time += max(0, cpu_usage - 65) * rng.uniform(2, 8)
        response_time = round(response_time, 2)
        http_status = 200
        is_reachable = True
    elif fault_type == "high_memory":
        cpu_usage = round(rng.triangular(8, 82, 40), 2)
        memory_usage = round(rng.triangular(68, 99, 90), 2)
        response_time = rng.triangular(25, 650, 120)

        # Higher memory makes a latency penalty more likely, but not certain.
        memory_pressure = (memory_usage - 68) / (99 - 68)
        if rng.random() < 0.7 * memory_pressure:
            response_time += (memory_usage - 68) * rng.uniform(1, 6)
        response_time = round(response_time, 2)
        http_status = 200
        is_reachable = True
    elif fault_type == "high_latency":
        cpu_usage = round(rng.triangular(8, 85, 40), 2)
        memory_usage = round(rng.triangular(25, 88, 55), 2)
        if rng.random() < 0.08:
            response_time = rng.triangular(4000, 6000, 4500)
        else:
            response_time = rng.triangular(250, 4000, 800)
        response_time = round(response_time, 2)
        http_status = 200
        is_reachable = True
    elif fault_type == "service_down":
        # A down service has no response time or HTTP status.
        cpu_usage = round(rng.triangular(5, 95, 40), 2)
        memory_usage = round(rng.triangular(20, 99, 55), 2)
        response_time = None
        http_status = None
        is_reachable = False
    else:
        raise ValueError("Unknown fault type: {}".format(fault_type))

    return {
        "cpu_usage_percent": cpu_usage,
        "memory_percent": memory_usage,
        "response_time_ms": response_time,
        "http_status": http_status,
        "is_reachable": is_reachable,
        "fault_type": fault_type,
    }


def generate_records():
    """Generate and shuffle a reproducible dataset of 1,000 records."""
    rng = random.Random(RANDOM_SEED)
    records = []

    for fault_type in FAULT_TYPES:
        for _ in range(RECORDS_PER_CATEGORY):
            records.append(create_record(rng, fault_type))

    rng.shuffle(records)
    return records


def save_records(records, output_path):
    """Write the generated records to the simulation CSV file."""
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELD_NAMES)
        writer.writeheader()
        writer.writerows(records)


def main():
    records = generate_records()
    counts = Counter(record["fault_type"] for record in records)

    output_path = Path(__file__).resolve().with_name("synthetic_metrics.csv")
    save_records(records, output_path)

    print("Total records: {}".format(len(records)))
    for fault_type in FAULT_TYPES:
        print("{}: {}".format(fault_type, counts[fault_type]))
    print("Saved dataset to: {}".format(output_path))


if __name__ == "__main__":
    main()
