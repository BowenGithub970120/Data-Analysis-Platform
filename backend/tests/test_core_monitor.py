"""
单元测试: backend/core/monitor.py

覆盖要点：
- SystemMonitor 初始化
- _should_save 逻辑
- _save_to_database（mock save_system_monitor_log）
- health_check 状态判断
- get_system_info, get_process_info
- get_cpu_info, get_memory_info, get_disk_info, get_network_info（with mock psutil）
"""

from unittest.mock import MagicMock, patch

import pytest

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def monitor():
    """创建监控器实例"""
    from backend.src.shared.core.monitor import SystemMonitor

    return SystemMonitor(auto_save=False)


# ── 初始化测试 ──────────────────────────────────────────────────────────────


class TestMonitorInit:
    """监控器初始化测试"""

    def test_init_defaults(self):
        from backend.src.shared.core.monitor import SystemMonitor

        # When LOGS_ENABLED is True (as in test environment), auto_save defaults to True
        # The default behavior is: auto_save = True (param) and LOGS_ENABLED
        m = SystemMonitor(auto_save=True)
        assert m.save_interval == 300
        # Verify the class can be instantiated with defaults
        m2 = SystemMonitor()
        assert m2.save_interval == 300

    def test_init_custom_interval(self):
        from backend.src.shared.core.monitor import SystemMonitor

        m = SystemMonitor(auto_save=False, save_interval=60)
        assert m.save_interval == 60

    def test_init_auto_save_false_explicit(self):
        from backend.src.shared.core.monitor import SystemMonitor

        m = SystemMonitor(auto_save=False)
        assert m.auto_save is False


# ── _should_save 测试 ───────────────────────────────────────────────────────


class TestShouldSave:
    """保存条件判断测试"""

    def test_no_auto_save(self, monitor):
        monitor.auto_save = False
        assert monitor._should_save() is False

    def test_interval_not_reached(self, monitor):
        monitor.auto_save = True
        monitor.save_interval = 300
        monitor.last_save_time = monitor.last_save_time  # just set
        assert monitor._should_save() is False

    def test_interval_reached(self, monitor):
        import time

        monitor.auto_save = True
        monitor.save_interval = 0  # immediate
        monitor.last_save_time = time.time() - 10
        assert monitor._should_save() is True


# ── _save_to_database 测试 ──────────────────────────────────────────────────


class TestSaveToDatabase:
    """数据库保存测试"""

    def test_save_with_logs_disabled(self, monitor):
        monitor._save_to_database({"test": "data"})
        # Should not raise

    def test_save_success(self, monitor):
        with (
            patch("backend.src.shared.core.monitor.LOGS_ENABLED", True),
            patch("backend.src.shared.core.monitor.save_system_monitor_log") as mock_save,
        ):
            monitor._save_to_database({"test": "data"})
            mock_save.assert_called_once_with({"test": "data"})

    def test_save_exception_handled(self, monitor):
        with (
            patch("backend.src.shared.core.monitor.LOGS_ENABLED", True),
            patch("backend.src.shared.core.monitor.save_system_monitor_log", side_effect=Exception("db error")),
        ):
            # Should not raise
            monitor._save_to_database({"test": "data"})


# ── get_cpu_info 测试 ───────────────────────────────────────────────────────


class TestGetCpuInfo:
    """CPU 信息测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_cpu_info_success(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        # SystemMonitor.__init__ 会启动后台 CPU 预热线程调用 cpu_percent(interval=0.1)，
        # 与 get_cpu_info 的两次调用交错，故 side_effect 按 percpu 参数而非调用次序返回。
        def cpu_percent_side_effect(*args, **kwargs):
            if kwargs.get("percpu"):
                return [30, 40, 50, 60]
            return 45.5  # overall

        mock_psutil.cpu_percent.side_effect = cpu_percent_side_effect
        mock_psutil.cpu_count.return_value = 8
        mock_freq = MagicMock()
        mock_freq.current = 3200.0
        mock_freq.min = 800.0
        mock_freq.max = 4500.0
        mock_psutil.cpu_freq.return_value = mock_freq
        mock_psutil.getloadavg.return_value = [1.0, 1.5, 2.0]

        m = SystemMonitor(auto_save=False)
        info = m.get_cpu_info()

        assert info["usage"] == 45.5
        assert info["count"] == 8
        assert info["frequency"]["current"] == 3200.0
        assert len(info["per_cpu"]) == 4
        assert len(info["load_average"]) == 3

    @patch("backend.src.shared.core.monitor.psutil")
    def test_cpu_info_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.cpu_percent.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        info = m.get_cpu_info()

        assert info["usage"] == 0
        assert info["count"] == 0
        assert info["per_cpu"] == []

    @patch("backend.src.shared.core.monitor.psutil")
    def test_cpu_freq_none(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        def cpu_percent_side_effect(*args, **kwargs):
            if kwargs.get("percpu"):
                return [10, 20, 30, 40]
            return 10.0  # overall

        mock_psutil.cpu_percent.side_effect = cpu_percent_side_effect
        mock_psutil.cpu_count.return_value = 4
        mock_psutil.cpu_freq.return_value = None

        m = SystemMonitor(auto_save=False)
        info = m.get_cpu_info()
        assert info["frequency"] == {"current": 0, "min": 0, "max": 0}


# ── get_memory_info 测试 ────────────────────────────────────────────────────


class TestGetMemoryInfo:
    """内存信息测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_memory_info_success(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mem = MagicMock()
        mem.total = 16000000000
        mem.available = 8000000000
        mem.used = 8000000000
        mem.free = 4000000000
        mem.percent = 50.0
        mock_psutil.virtual_memory.return_value = mem

        swap = MagicMock()
        swap.total = 8000000000
        swap.used = 0
        swap.free = 8000000000
        swap.percent = 0.0
        mock_psutil.swap_memory.return_value = swap

        m = SystemMonitor(auto_save=False)
        info = m.get_memory_info()

        assert info["total"] == 16000000000
        assert info["percent"] == 50.0
        assert "swap" in info

    @patch("backend.src.shared.core.monitor.psutil")
    def test_memory_info_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.virtual_memory.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        info = m.get_memory_info()

        assert info["total"] == 0
        assert info["percent"] == 0


# ── get_disk_info 测试 ──────────────────────────────────────────────────────


class TestGetDiskInfo:
    """磁盘信息测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_disk_info_success(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        partition = MagicMock()
        partition.device = "/dev/sda1"
        partition.mountpoint = "/"
        partition.fstype = "ext4"
        mock_psutil.disk_partitions.return_value = [partition]

        usage = MagicMock()
        usage.total = 500000000000
        usage.used = 200000000000
        usage.free = 300000000000
        usage.percent = 40.0
        mock_psutil.disk_usage.return_value = usage

        m = SystemMonitor(auto_save=False)
        info = m.get_disk_info()

        assert len(info) == 1
        assert info[0]["mountpoint"] == "/"
        assert info[0]["percent"] == 40.0

    @patch("backend.src.shared.core.monitor.psutil")
    def test_disk_info_permission_error(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        partition = MagicMock()
        mock_psutil.disk_partitions.return_value = [partition]
        mock_psutil.disk_usage.side_effect = PermissionError("access denied")

        m = SystemMonitor(auto_save=False)
        info = m.get_disk_info()
        assert info == []

    @patch("backend.src.shared.core.monitor.psutil")
    def test_disk_info_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.disk_partitions.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        info = m.get_disk_info()
        assert info == []


# ── get_network_info 测试 ───────────────────────────────────────────────────


class TestGetNetworkInfo:
    """网络信息测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_network_info_success(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        net = MagicMock()
        net.bytes_sent = 1000000
        net.bytes_recv = 2000000
        net.packets_sent = 5000
        net.packets_recv = 6000
        net.errin = 0
        net.errout = 0
        net.dropin = 0
        net.dropout = 0
        mock_psutil.net_io_counters.return_value = net

        m = SystemMonitor(auto_save=False)
        info = m.get_network_info()

        assert info["bytes_sent"] == 1000000
        assert info["bytes_recv"] == 2000000

    @patch("backend.src.shared.core.monitor.psutil")
    def test_network_info_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.net_io_counters.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        info = m.get_network_info()
        assert info == {}


# ── get_process_info 测试 ───────────────────────────────────────────────────


class TestGetProcessInfo:
    """进程信息测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_process_info_success(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.pids.return_value = [1, 2, 3]
        proc = MagicMock()
        proc.pid = 42
        proc.name.return_value = "python"
        proc.cpu_percent.return_value = 5.0
        proc.memory_percent.return_value = 2.5
        mem_info = MagicMock()
        mem_info.rss = 100000000
        mem_info.vms = 500000000
        proc.memory_info.return_value = mem_info
        proc.num_threads.return_value = 10
        proc.create_time.return_value = 1700000000.0
        mock_psutil.Process.return_value = proc

        m = SystemMonitor(auto_save=False)
        info = m.get_process_info()

        assert info["total"] == 3
        assert info["current"]["pid"] == 42
        assert info["current"]["num_threads"] == 10

    @patch("backend.src.shared.core.monitor.psutil")
    def test_process_info_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.pids.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        info = m.get_process_info()
        assert info["total"] == 0


# ── get_system_info 测试 ────────────────────────────────────────────────────


class TestGetSystemInfo:
    """系统基本信息测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_system_info_success(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.boot_time.return_value = 1700000000.0
        m = SystemMonitor(auto_save=False)
        info = m.get_system_info()

        assert "platform" in info
        assert "python_version" in info
        assert "boot_time" in info
        assert "uptime_seconds" in info

    @patch("backend.src.shared.core.monitor.psutil")
    def test_system_info_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.boot_time.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        info = m.get_system_info()
        assert info == {}


# ── health_check 测试 ───────────────────────────────────────────────────────


class TestHealthCheck:
    """健康检查测试"""

    @patch("backend.src.shared.core.monitor.psutil")
    def test_healthy_status(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.cpu_percent.return_value = [30, 40]
        mock_psutil.cpu_count.return_value = 4
        mock_freq = MagicMock()
        mock_freq.current = 3000
        mock_freq.min = 800
        mock_freq.max = 4500
        mock_psutil.cpu_freq.return_value = mock_freq

        mem = MagicMock()
        mem.total = 16000000000
        mem.available = 8000000000
        mem.used = 8000000000
        mem.free = 4000000000
        mem.percent = 50.0
        mock_psutil.virtual_memory.return_value = mem

        swap = MagicMock(total=0, used=0, free=0, percent=0)
        mock_psutil.swap_memory.return_value = swap

        partition = MagicMock()
        mock_psutil.disk_partitions.return_value = [partition]
        usage = MagicMock(total=500000000000, used=100000000000, free=400000000000, percent=20.0)
        mock_psutil.disk_usage.return_value = usage

        m = SystemMonitor(auto_save=False)
        result = m.health_check()

        assert result["status"] == "healthy"
        assert len(result["issues"]) == 0

    @patch("backend.src.shared.core.monitor.psutil")
    def test_critical_cpu(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        def cpu_percent_side_effect(*args, **kwargs):
            if kwargs.get("percpu"):
                return [95]
            return 95  # overall

        mock_psutil.cpu_percent.side_effect = cpu_percent_side_effect
        mock_psutil.cpu_count.return_value = 4
        mock_freq = MagicMock(current=3000, min=800, max=4500)
        mock_psutil.cpu_freq.return_value = mock_freq

        mem = MagicMock(total=16000000000, available=8000000000, used=8000000000, free=4000000000, percent=50.0)
        mock_psutil.virtual_memory.return_value = mem
        mock_psutil.swap_memory.return_value = MagicMock(total=0, used=0, free=0, percent=0)
        mock_psutil.disk_partitions.return_value = []
        mock_psutil.getloadavg.return_value = [5, 4, 3]

        m = SystemMonitor(auto_save=False)
        result = m.health_check()

        assert result["status"] == "critical"
        assert any(i["type"] == "cpu" for i in result["issues"])

    @patch("backend.src.shared.core.monitor.psutil")
    def test_warning_memory(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.cpu_percent.return_value = [30]
        mock_psutil.cpu_count.return_value = 4
        mock_freq = MagicMock(current=3000, min=800, max=4500)
        mock_psutil.cpu_freq.return_value = mock_freq

        mem = MagicMock(total=16000000000, available=2400000000, used=13600000000, free=2400000000, percent=85.0)
        mock_psutil.virtual_memory.return_value = mem
        mock_psutil.swap_memory.return_value = MagicMock(total=0, used=0, free=0, percent=0)
        mock_psutil.disk_partitions.return_value = []

        m = SystemMonitor(auto_save=False)
        result = m.health_check()

        assert result["status"] == "warning"
        assert any(i["type"] == "memory" for i in result["issues"])

    @patch("backend.src.shared.core.monitor.psutil")
    def test_critical_disk(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.cpu_percent.return_value = [30]
        mock_psutil.cpu_count.return_value = 4
        mock_freq = MagicMock(current=3000, min=800, max=4500)
        mock_psutil.cpu_freq.return_value = mock_freq

        mem = MagicMock(total=16000000000, available=8000000000, used=8000000000, free=4000000000, percent=50.0)
        mock_psutil.virtual_memory.return_value = mem
        mock_psutil.swap_memory.return_value = MagicMock(total=0, used=0, free=0, percent=0)

        partition = MagicMock()
        mock_psutil.disk_partitions.return_value = [partition]
        usage = MagicMock(total=500000000000, used=475000000000, free=25000000000, percent=95.0)
        mock_psutil.disk_usage.return_value = usage

        m = SystemMonitor(auto_save=False)
        result = m.health_check()

        assert result["status"] == "critical"
        assert any(i["type"] == "disk" for i in result["issues"])

    @patch("backend.src.shared.core.monitor.psutil")
    def test_health_check_exception(self, mock_psutil):
        from backend.src.shared.core.monitor import SystemMonitor

        mock_psutil.cpu_percent.side_effect = Exception("error")
        m = SystemMonitor(auto_save=False)
        result = m.health_check()

        assert result["status"] == "error"
        assert len(result["issues"]) > 0


# ── get_all_metrics 测试 ────────────────────────────────────────────────────


class TestGetAllMetrics:
    """全量指标测试"""

    def test_get_all_metrics_structure(self):
        from backend.src.shared.core.monitor import SystemMonitor

        m = SystemMonitor(auto_save=False)
        with patch.object(m, "get_system_info", return_value={}):
            with patch.object(m, "get_cpu_info", return_value={}):
                with patch.object(m, "get_memory_info", return_value={}):
                    with patch.object(m, "get_disk_info", return_value=[]):
                        with patch.object(m, "get_network_info", return_value={}):
                            with patch.object(m, "get_process_info", return_value={}):
                                metrics = m.get_all_metrics()

        assert "timestamp" in metrics
        assert "system" in metrics
        assert "cpu" in metrics
        assert "memory" in metrics
        assert "disk" in metrics
        assert "network" in metrics
        assert "process" in metrics
