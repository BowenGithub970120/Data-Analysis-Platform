"""并发回归测试：验证 CRAWLER_REGISTRY 在并发遍历+注册时不再抛 RuntimeError。"""

import threading
import time

from backend.src.apps.business_crawler.miniapp.base_crawler import (
    _REGISTRY_LOCK,
    CRAWLER_REGISTRY,
    snapshot_registry,
    snapshot_registry_items,
)


def test_concurrent_snapshot_and_register():
    """多线程并发：一边遍历快照，一边模拟注册新爬虫，不应抛异常。"""
    errors = []
    iterations = 50

    def snapshot_worker():
        for _ in range(iterations):
            try:
                snap = snapshot_registry()
                # 快照应至少包含已注册的爬虫（测试环境至少 abagui + cokuai）
                assert isinstance(snap, list)
            except Exception as e:
                errors.append(e)

    def register_worker():
        for i in range(iterations):
            try:
                # 模拟 __init_subclass__ 注册行为
                with _REGISTRY_LOCK:
                    CRAWLER_REGISTRY[f"_test_{i}"] = object()
                time.sleep(0.001)
            except Exception as e:
                errors.append(e)

    threads = []
    for _ in range(4):
        threads.append(threading.Thread(target=snapshot_worker))
        threads.append(threading.Thread(target=register_worker))

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # 清理测试键
    with _REGISTRY_LOCK:
        for i in range(iterations):
            CRAWLER_REGISTRY.pop(f"_test_{i}", None)

    assert not errors, f"并发测试出错: {errors}"


def test_snapshot_includes_all_registered():
    """快照应包含所有已注册爬虫（至少 abagui + cokuai）。"""
    # 确保 miniapp 包已被 eager import（触发注册）
    import backend.src.apps.business_crawler.miniapp  # noqa: F401

    items = snapshot_registry_items()
    ids = [id_ for id_, _ in items]
    # 至少应有 abagui 和 cokuai（具体 miniapp_id 取决于实现）
    assert len(ids) >= 2, f"注册表应至少含 2 个爬虫，实际: {ids}"
    # 快照值应与实时注册表一致（在无并发写入时）
    with _REGISTRY_LOCK:
        assert set(ids) == set(CRAWLER_REGISTRY.keys())
