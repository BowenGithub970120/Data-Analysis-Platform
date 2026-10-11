"""领域值对象定义。

包含 Cattle Global 模块使用的枚举类型。
"""

from enum import Enum


class DataSourceType(str, Enum):
    """数据源采集方式类型。

    Attributes:
        API: 通过 REST API 拉取数据
        CSV_DOWNLOAD: 下载 CSV 文件后解析导入
        XLSX_DOWNLOAD: 下载 Excel 文件后解析导入
        PDF_DOWNLOAD: 下载 PDF 文件后解析导入
        WEB_SCRAPE: 网页爬虫采集
        MANUAL_IMPORT: 手动导入
    """

    API = "api"
    CSV_DOWNLOAD = "csv_download"
    XLSX_DOWNLOAD = "xlsx_download"
    PDF_DOWNLOAD = "pdf_download"
    WEB_SCRAPE = "web_scrape"
    MANUAL_IMPORT = "manual_import"


class FetchStatus(str, Enum):
    """采集任务执行状态。

    Attributes:
        PENDING: 等待执行
        RUNNING: 执行中
        COMPLETED: 已完成
        FAILED: 执行失败
        SKIPPED: 未达更新窗口而跳过（独立状态，既不算成功也不算失败；
                 避免 japan_estat monthly:15 等非更新窗口源污染"成功数"）
    """

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class CrawlLogStatus(str, Enum):
    """采集日志状态枚举（领域层定义，与基础设施解耦）。

    Attributes:
        SUCCESS: 采集成功
        FAILED: 采集失败
        SKIPPED: 未达更新窗口而跳过
    """

    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
