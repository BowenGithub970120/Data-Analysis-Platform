"""市场洞察分析引擎。

此模块是分析引擎结构：domain 用 models.py 承载领域模型、application 用
orchestrator.py 编排、api 用 routers/ 暴露，非标准 CQRS 四层命名。
"""

__architecture_pattern__ = "engine"
