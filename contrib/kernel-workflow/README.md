# Kernel workflow helpers

These optional scripts and kernel configuration fragments are not part of
workstream's runtime. They are examples for building source trees selected by a
stream and expect the caller to provide `STREAM_DIR` (and, where documented,
other source paths).

They intentionally contain no VM launch or backend behavior. VM configuration
belongs in vmrun targets and backends.
