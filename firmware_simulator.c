/*
 * SWYNEX Embedded Systems Internship - Curriculum V2 / Task 02
 * Portable C99 Firmware Reference: Simulated Read & Threshold State Logic
 * Compile: gcc -std=c99 -Wall -Wextra -O2 firmware_simulator.c -o firmware_simulator
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>

typedef enum {
    STATE_NORMAL_OK = 0,
    STATE_WARNING_NEAR_THRESHOLD,
    STATE_ALARM_HIGH,
    STATE_FAULT_MISSING_DATA,
    STATE_FAULT_CONSTRAINT_VIOLATION
} FirmwareState;

typedef struct {
    char sample_id[32];
    char timestamp[32];
    char sensor[24];
    bool has_value;
    double value;
    bool has_threshold;
    double threshold;
    char status[16];
} SensorSample;

static const char* state_to_str(FirmwareState st) {
    switch (st) {
        case STATE_NORMAL_OK: return "NORMAL_OK";
        case STATE_WARNING_NEAR_THRESHOLD: return "WARNING_NEAR_THRESHOLD";
        case STATE_ALARM_HIGH: return "ALARM_HIGH";
        case STATE_FAULT_MISSING_DATA: return "FAULT_MISSING_DATA";
        case STATE_FAULT_CONSTRAINT_VIOLATION: return "FAULT_CONSTRAINT_VIOLATION";
        default: return "UNKNOWN";
    }
}

static bool check_sensor_bounds(const char* sensor, double value, double threshold) {
    if (threshold <= 0.0) return false;
    if (strcmp(sensor, "voltage") == 0) {
        return (value >= 0.0 && value <= 250.0);
    } else if (strcmp(sensor, "current") == 0) {
        return (value >= 0.0 && value <= 100.0);
    } else if (strcmp(sensor, "temperature") == 0) {
        return (value >= -40.0 && value <= 150.0);
    }
    return false;
}

FirmwareState firmware_evaluate_sample(const SensorSample* s) {
    if (!s->has_value || !s->has_threshold || strlen(s->sample_id) == 0 || strlen(s->sensor) == 0) {
        return STATE_FAULT_MISSING_DATA;
    }
    if (!check_sensor_bounds(s->sensor, s->value, s->threshold)) {
        return STATE_FAULT_CONSTRAINT_VIOLATION;
    }
    if (s->value > s->threshold) {
        return STATE_ALARM_HIGH;
    }
    if (s->value >= 0.90 * s->threshold) {
        return STATE_WARNING_NEAR_THRESHOLD;
    }
    return STATE_NORMAL_OK;
}

int main(void) {
    SensorSample demo_samples[] = {
        {"SAMPLE-0001", "2026-01-01T08:00:00Z", "voltage", true, 42.0, true, 60.0, "open"},
        {"SAMPLE-0003", "2026-01-01T10:00:00Z", "temperature", true, 71.0, true, 56.0, "pending"},
        {"SYN-MISS-001", "2026-01-03T08:00:00Z", "voltage", false, 0.0, true, 60.0, "open"},
        {"SYN-VIOL-001", "2026-01-03T10:00:00Z", "voltage", true, -15.0, true, 60.0, "open"}
    };
    size_t count = sizeof(demo_samples) / sizeof(demo_samples[0]);
    for (size_t i = 0; i < count; ++i) {
        FirmwareState st = firmware_evaluate_sample(&demo_samples[i]);
        printf("[C-FW-SIM] %s | sensor=%s | state=%s\n",
               demo_samples[i].sample_id, demo_samples[i].sensor, state_to_str(st));
    }
    return 0;
}
