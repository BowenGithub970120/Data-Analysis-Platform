"""
backend.src.apps.workflow.infrastructure.engine — 工作流引擎模块
=================================================

提供可视化工作流编排的核心能力：
- BaseWorkNode: 工作节点基类
- @work_node: 节点注册装饰器
- @ui: UI 元数据装饰器
- NodeLoader: 动态节点加载器
- DataPassthrough: 节点间数据传递
- WorkflowExecutor: 工作流执行器
"""
