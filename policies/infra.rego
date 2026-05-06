package policy.infra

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
        "ok": input.disk_free_gb >= data.thresholds.min_disk_free_gb,
        "reason": sprintf("Disk free (%.1fGB) is below minimum (%.1fGB)", [input.disk_free_gb, data.thresholds.min_disk_free_gb])
    },
    {
        "ok": input.cpu_load <= data.thresholds.max_cpu_load,
        "reason": sprintf("CPU load (%.2f) exceeds maximum (%.2f)", [input.cpu_load, data.thresholds.max_cpu_load])
    }
]
