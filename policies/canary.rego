package policy.canary

import future.keywords.if
import future.keywords.in

default allow := false
default deny_reasons := []

allow if {
    count(deny_reasons) == 0
}

deny_reasons := reasons if {
    reasons := [r |
        some check in checks
        not check.ok
        r := check.reason
    ]
}

checks := [
    {
        "ok": input.error_rate <= data.thresholds.max_error_rate,
        "reason": sprintf("Error rate (%.2f%%) exceeds maximum (%.2f%%)", [input.error_rate * 100, data.thresholds.max_error_rate * 100])
    },
    {
        "ok": input.p99_latency_ms <= data.thresholds.max_p99_latency_ms,
        "reason": sprintf("P99 latency (%.0fms) exceeds maximum (%.0fms)", [input.p99_latency_ms, data.thresholds.max_p99_latency_ms])
    }
]
