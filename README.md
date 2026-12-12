# SWYNEX Embedded Systems Internship — Curriculum V2 / Task 02
## Simulated Firmware: Sensor Monitor (Read & Threshold State Logic)

### 1. Overview & Workflow
This project implements deterministic simulated firmware for a multi-channel sensor monitor (`voltage`, `current`, `temperature`). It reads supplied synthetic sensor telemetry (`practice-data.csv` and `mock-input.json`), enforces engineering boundary constraints without silently replacing missing values, and outputs evaluated firmware states alongside execution logs.

**Original-to-Output Workflow:**
1. **Input Ingestion (`input/`):** Loads `practice-data.csv` (24 records, 6 fields) or `mock-input.json`, plus clearly labeled synthetic edge-case datasets (`synthetic-empty-input.csv`, `synthetic-missing-input.csv`, `synthetic-constraint-violation.csv`).
2. **Firmware Simulation (`src/firmware_simulator.py` & `src/firmware_simulator.c`):** Validates schema presence, ISO-8601 timestamps, allowed sensor channels, numeric integrity, and physical bounds before running the threshold state machine.
3. **Working Output (`output/`):** Produces `working-output-practice-data.csv` (preserving all 6 original fields plus `firmware_state`, `alert_flag`, and `diagnostic_note`).
4. **Validation Evidence (`validation/`):** Records expected vs. observed results in `validation-template.csv` backed by raw execution logs (`T01`–`T03`).

---

### 2. Tools & Setup
- **Primary Simulator:** Python 3 (`src/firmware_simulator.py` — uses Python standard library only: `argparse`, `csv`, `json`, `os`, `sys`, `datetime`; zero third-party dependencies).
- **Embedded C99 Parity Reference:** GCC C99 (`src/firmware_simulator.c`) demonstrating identical state-machine logic for microcontroller targets.
- **Environment:** Local/sandbox execution using synthetic inputs only; zero credentials, API keys, or external network calls.

#### How to Reproduce
Run the following commands from the root of the extracted folder:
```bash
# T01: Run on supplied practice-data.csv
python3 src/firmware_simulator.py --input input/practice-data.csv --output output/working-output-practice-data.csv --log validation/T01_normal_run.log

# T01b: Run on supplied mock-input.json
python3 src/firmware_simulator.py --input input/mock-input.json --output output/working-output-mock-json.csv --log validation/T01b_json_parity_run.log

# T02a & T02b: Run on synthetic empty and missing-field cases
python3 src/firmware_simulator.py --input input/synthetic-empty-input.csv --output output/output-empty-input.csv --log validation/T02a_empty_input.log
python3 src/firmware_simulator.py --input input/synthetic-missing-input.csv --output output/output-missing-input.csv --log validation/T02b_missing_fields.log

# T03: Run on synthetic constraint-violation cases
python3 src/firmware_simulator.py --input input/synthetic-constraint-violation.csv --output output/output-constraint-violation.csv --log validation/T03_constraint_violation.log
```

---

### 3. Documented Schema, Assumptions & Design Decisions

#### Input Fields & Units (`data-dictionary.csv`)
| Field | Type / Format | Meaning / Simulated Unit | Handling Rule |
| :--- | :--- | :--- | :--- |
| `sample_id` | String (`SAMPLE-0001`) | Synthetic sample identifier | Preserved verbatim as text |
| `timestamp` | ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`) | Sample acquisition timestamp | Validated for ISO-8601 syntax |
| `sensor` | String (`voltage`, `current`, `temperature`) | Sensor channel (`V`, `A`, `°C` simulated) | Must match supported channel list |
| `value` | Numeric | Measured sensor value | Never silently imputed if blank/missing |
| `threshold` | Numeric (`> 0`) | Upper alarm threshold | Must be strictly positive (`> 0`) |
| `status` | String (`open`, `pending`, `closed`) | Upstream workflow status | Preserved verbatim from input |

#### Firmware State Machine & Decisions
1. **Non-Destructive Missing-Data Handling:** Per task rules, missing `value` or `threshold` fields are never replaced with `0` or averages; they immediately transition the sample to `FAULT_MISSING_DATA` (`alert_flag = 1`).
2. **Physical Range Constraints:** Because `data-dictionary.csv` defines values as fictional practice numbers, explicit engineering bounds are enforced to catch corrupted sensor reads:
   - `voltage`: `[0.0, 250.0]`
   - `current`: `[0.0, 100.0]`
   - `temperature`: `[-40.0, 150.0]`
   - `threshold`: must be `> 0.0`
   Violations transition to `FAULT_CONSTRAINT_VIOLATION` (`alert_flag = 1`).
3. **Threshold Comparison Logic:**
   - `value > threshold` -> `ALARM_HIGH` (`alert_flag = 1`)
   - `0.90 * threshold <= value <= threshold` -> `WARNING_NEAR_THRESHOLD` (`alert_flag = 1`)
   - `value < 0.90 * threshold` -> `NORMAL_OK` (`alert_flag = 0`)
4. **Baseline Reconstruction:** Since Task 01 output was not attached, a clean baseline was reconstructed directly from the supplied `practice-data.csv` and `mock-input.json` (which share identical 24-record payloads).

---

### 4. Validation Summary (`validation/validation-template.csv`)
- **T01 (Normal Input):** 24/24 records in `practice-data.csv` evaluated cleanly (`11 NORMAL_OK`, `13 ALARM_HIGH`, `0` faults). `mock-input.json` produced 100% identical state classifications.
- **T02 (Empty / Missing Input):** `synthetic-empty-input.csv` (0 rows) logged a clean warning without generating synthetic rows; `synthetic-missing-input.csv` (2 rows with blank `value` or `threshold`) flagged both records as `FAULT_MISSING_DATA` while keeping blank fields intact.
- **T03 (Constraint Violation):** `synthetic-constraint-violation.csv` (4 rows: negative voltage `-15`, unknown sensor `pressure`, out-of-range temperature `160`, negative threshold `-5`) flagged all 4 rows as `FAULT_CONSTRAINT_VIOLATION`.

---

### 5. Limitations
1. **Stateless Sample Evaluation:** Each record is evaluated independently without cross-sample temporal filtering (e.g., debounce counters, moving-average noise filtering, or hysteresis bands between consecutive timestamps).
2. **Batch File Simulation vs. Real-Time ISR:** Sensor reads are replayed from static CSV/JSON files rather than hardware ADC registers, DMA buffers, or RTOS timer interrupts.
3. **Synthetic Thresholds:** Thresholds are read per-row from the input dataset rather than stored in simulated non-volatile EEPROM/Flash configuration registers.
