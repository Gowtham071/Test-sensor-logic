#!/usr/bin/env python3
"""
SWYNEX Embedded Systems Internship - Curriculum V2 / Task 02
Simulated Firmware: Sensor Monitor (Read & Threshold State Logic)

Features:
- Reads structured sensor telemetry (CSV or JSON) preserving original fields.
- Validates constraints without silently replacing missing values.
- Evaluates deterministic threshold state transitions (NORMAL, WARNING, ALARM, FAULT_MISSING_DATA, FAULT_CONSTRAINT_VIOLATION).
- Emits detailed execution logs and structured working output CSV.
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime

# Documented firmware constraints (synthetic engineering bounds)
ALLOWED_SENSORS = {
    "voltage": {"unit": "V (simulated)", "min": 0.0, "max": 250.0},
    "current": {"unit": "A (simulated)", "min": 0.0, "max": 100.0},
    "temperature": {"unit": "degC (simulated)", "min": -40.0, "max": 150.0},
}

REQUIRED_FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]
WARNING_BAND_RATIO = 0.90  # >= 90% of threshold triggers PRE_ALARM_WARNING


def parse_float_strict(raw_val):
    if raw_val is None:
        return None
    text = str(raw_val).strip()
    if text == "" or text.lower() in {"na", "nan", "null", "none"}:
        return None
    try:
        return float(text)
    except ValueError:
        return "INVALID_NUMERIC"


def validate_iso_timestamp(ts_str):
    if not ts_str or not str(ts_str).strip():
        return False
    try:
        datetime.fromisoformat(str(ts_str).strip().replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def evaluate_sample(row):
    """
    Core simulated firmware read & threshold state machine.
    Does NOT silently impute or overwrite missing/invalid values.
    """
    sample_id = str(row.get("sample_id", "")).strip()
    timestamp = str(row.get("timestamp", "")).strip()
    sensor = str(row.get("sensor", "")).strip().lower()
    raw_value = row.get("value", "")
    raw_threshold = row.get("threshold", "")
    input_status = str(row.get("status", "")).strip()

    # 1. Check missing fields (never silently replace)
    missing_cols = [
        col for col in REQUIRED_FIELDS
        if row.get(col) is None or str(row.get(col)).strip() == ""
    ]
    if missing_cols:
        return {
            "sample_id": sample_id or "MISSING_ID",
            "timestamp": timestamp,
            "sensor": sensor,
            "value": raw_value,
            "threshold": raw_threshold,
            "status": input_status,
            "firmware_state": "FAULT_MISSING_DATA",
            "alert_flag": 1,
            "diagnostic_note": f"Missing required field(s): {', '.join(missing_cols)}; value not imputed"
        }

    # 2. Check timestamp format
    if not validate_iso_timestamp(timestamp):
        return {
            "sample_id": sample_id,
            "timestamp": timestamp,
            "sensor": sensor,
            "value": raw_value,
            "threshold": raw_threshold,
            "status": input_status,
            "firmware_state": "FAULT_CONSTRAINT_VIOLATION",
            "alert_flag": 1,
            "diagnostic_note": f"Invalid ISO-8601 timestamp '{timestamp}'"
        }

    # 3. Check supported sensor channel
    if sensor not in ALLOWED_SENSORS:
        return {
            "sample_id": sample_id,
            "timestamp": timestamp,
            "sensor": sensor,
            "value": raw_value,
            "threshold": raw_threshold,
            "status": input_status,
            "firmware_state": "FAULT_CONSTRAINT_VIOLATION",
            "alert_flag": 1,
            "diagnostic_note": f"Unsupported sensor channel '{sensor}' (allowed: {', '.join(ALLOWED_SENSORS.keys())})"
        }

    # 4. Parse numeric value and threshold
    val = parse_float_strict(raw_value)
    thresh = parse_float_strict(raw_threshold)
    if val == "INVALID_NUMERIC" or thresh == "INVALID_NUMERIC" or val is None or thresh is None:
        return {
            "sample_id": sample_id,
            "timestamp": timestamp,
            "sensor": sensor,
            "value": raw_value,
            "threshold": raw_threshold,
            "status": input_status,
            "firmware_state": "FAULT_CONSTRAINT_VIOLATION",
            "alert_flag": 1,
            "diagnostic_note": "Non-numeric value or threshold detected"
        }

    # 5. Constraint checks: threshold must be > 0, and reading must lie within sensor physical bounds
    bounds = ALLOWED_SENSORS[sensor]
    if thresh <= 0:
        return {
            "sample_id": sample_id,
            "timestamp": timestamp,
            "sensor": sensor,
            "value": raw_value,
            "threshold": raw_threshold,
            "status": input_status,
            "firmware_state": "FAULT_CONSTRAINT_VIOLATION",
            "alert_flag": 1,
            "diagnostic_note": f"Constraint violation: threshold ({thresh}) must be > 0"
        }

    if val < bounds["min"] or val > bounds["max"]:
        return {
            "sample_id": sample_id,
            "timestamp": timestamp,
            "sensor": sensor,
            "value": raw_value,
            "threshold": raw_threshold,
            "status": input_status,
            "firmware_state": "FAULT_CONSTRAINT_VIOLATION",
            "alert_flag": 1,
            "diagnostic_note": f"Constraint violation: {sensor} value {val} outside [{bounds['min']}, {bounds['max']}]"
        }

    # 6. Threshold state logic
    if val > thresh:
        fw_state = "ALARM_HIGH"
        alert_flag = 1
        note = f"Reading ({val}) exceeded threshold ({thresh}) by {round(val - thresh, 2)}"
    elif val >= (WARNING_BAND_RATIO * thresh):
        fw_state = "WARNING_NEAR_THRESHOLD"
        alert_flag = 1
        note = f"Reading ({val}) within 90% warning band of threshold ({thresh})"
    else:
        fw_state = "NORMAL_OK"
        alert_flag = 0
        note = f"Reading ({val}) within safe operating range (< {thresh})"

    return {
        "sample_id": sample_id,
        "timestamp": timestamp,
        "sensor": sensor,
        "value": raw_value,
        "threshold": raw_threshold,
        "status": input_status,
        "firmware_state": fw_state,
        "alert_flag": alert_flag,
        "diagnostic_note": note
    }


def load_records(input_path):
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if os.path.getsize(input_path) == 0:
        return []

    ext = os.path.splitext(input_path)[1].lower()
    if ext == ".json":
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("JSON root must be an array of sample objects.")
            return data
    elif ext == ".csv":
        with open(input_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                return []
            missing_headers = [c for c in REQUIRED_FIELDS if c not in reader.fieldnames]
            if missing_headers:
                raise ValueError(f"Missing required CSV header columns: {missing_headers}")
            return list(reader)
    else:
        raise ValueError(f"Unsupported input format '{ext}'. Use .csv or .json.")


def run_simulation(input_path, output_path, log_path=None):
    records = load_records(input_path)
    results = []
    logs = []

    header_banner = f"[FW-SIM] Starting sensor monitor simulation | input={input_path} | records={len(records)}"
    logs.append(header_banner)

    if len(records) == 0:
        warn_msg = "[FW-SIM] WARNING: Input dataset contains 0 records (empty input). Halting processing cleanly without fabricating data."
        logs.append(warn_msg)
    else:
        for idx, row in enumerate(records, start=1):
            res = evaluate_sample(row)
            results.append(res)
            logs.append(
                f"[READ #{idx:02d}] id={res['sample_id']} | sensor={res['sensor']} | "
                f"val={res['value']} | thresh={res['threshold']} | orig_status={res['status']} "
                f"-> state={res['firmware_state']} (alert={res['alert_flag']}) | {res['diagnostic_note']}"
            )

    summary = {
        "total_records": len(results),
        "NORMAL_OK": sum(1 for r in results if r["firmware_state"] == "NORMAL_OK"),
        "WARNING_NEAR_THRESHOLD": sum(1 for r in results if r["firmware_state"] == "WARNING_NEAR_THRESHOLD"),
        "ALARM_HIGH": sum(1 for r in results if r["firmware_state"] == "ALARM_HIGH"),
        "FAULT_MISSING_DATA": sum(1 for r in results if r["firmware_state"] == "FAULT_MISSING_DATA"),
        "FAULT_CONSTRAINT_VIOLATION": sum(1 for r in results if r["firmware_state"] == "FAULT_CONSTRAINT_VIOLATION"),
    }
    logs.append(f"[FW-SIM] Summary: {json.dumps(summary)}")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    out_fields = REQUIRED_FIELDS + ["firmware_state", "alert_flag", "diagnostic_note"]
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(results)

    if log_path:
        os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
        with open(log_path, "w", encoding="utf-8") as lf:
            lf.write("\n".join(logs) + "\n")

    return results, summary, logs


def main():
    parser = argparse.ArgumentParser(description="SWYNEX Task 02: Simulated Firmware Sensor Monitor")
    parser.add_argument("--input", required=True, help="Path to input CSV or JSON file")
    parser.add_argument("--output", required=True, help="Path to output CSV file")
    parser.add_argument("--log", required=False, help="Optional path to save execution log")
    args = parser.parse_args()

    try:
        _, summary, logs = run_simulation(args.input, args.output, args.log)
        for line in logs:
            print(line)
        sys.exit(0)
    except Exception as exc:
        err_msg = f"[FW-SIM] CRITICAL_ERROR: {exc}"
        print(err_msg, file=sys.stderr)
        if args.log:
            os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
            with open(args.log, "w", encoding="utf-8") as lf:
                lf.write(err_msg + "\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
