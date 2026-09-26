"""worker_jobs 持久化 job 层（J02+J02b/J03）。

唯一实现：``store``。表结构由 migrations/ 管理（scheduler.db 的 0002），
本包**绝不建表**。开关语义见 ``backend.src.shared.core.jobs.backend``。
"""

from backend.src.shared.core.jobs.store import (  # noqa: F401
    Job,
    JobsError,
    claim_next,
    default_idempotency_key,
    enqueue,
    fail,
    finish,
    recover_stale,
    stats,
)
