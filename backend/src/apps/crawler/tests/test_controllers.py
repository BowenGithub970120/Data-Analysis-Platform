"""crawler API 控制器单元测试。

测试 api/controllers.py、controllers_sources.py、controllers_tasks.py 的端点函数。
使用 mock 替换模块级仓储实例和权限检查，不启动真实 HTTP 服务。
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.src.apps.crawler.api import controllers as ctrl
from backend.src.apps.crawler.api import controllers_sources, controllers_tasks
from backend.src.apps.crawler.api.schemas import (
    ArticleBatchDeleteRequest,
    ArticleCreateRequest,
    ArticleUpdateRequest,
    CrawlTaskCreateRequest,
    CrawlTaskStatusUpdateRequest,
    DataSourceCreateRequest,
    DataSourceUpdateRequest,
)
from backend.src.apps.crawler.domain.entities import Article, CrawlTask, DataSource

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 文章端点 (/api/v1/crawler/articles/*)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestArticleEndpoints:
    """文章相关 API 端点测试。"""

    async def test_get_articles(self) -> None:
        """获取文章列表。"""
        mock_repo = MagicMock()
        articles = [Article(id=1, title="文章A"), Article(id=2, title="文章B")]
        mock_repo.get_all.return_value = (articles, 2)

        with patch.object(ctrl, "_article_repo", mock_repo):
            result = await ctrl.get_articles(
                keyword="牛肉",
                page=1,
                page_size=20,
            )

        assert len(result["data"]) == 2
        assert result["total"] == 2
        assert result["page"] == 1
        mock_repo.get_all.assert_called_once()

    async def test_get_articles_no_filters(self) -> None:
        """无过滤条件获取文章列表。"""
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = ([], 0)

        with patch.object(ctrl, "_article_repo", mock_repo):
            result = await ctrl.get_articles()

        assert result["total"] == 0
        assert result["data"] == []

    async def test_get_sources(self) -> None:
        """获取所有来源。"""
        mock_repo = MagicMock()
        mock_repo.get_sources.return_value = ["必孚", "牧集"]

        with patch.object(ctrl, "_article_repo", mock_repo):
            result = await ctrl.get_sources()

        assert result["success"] is True
        assert "必孚" in result["data"]

    async def test_get_filter_options(self) -> None:
        """获取筛选选项。"""
        mock_repo = MagicMock()
        mock_repo.get_filter_options.return_value = {"categories": ["市场"]}

        with patch.object(ctrl, "_article_repo", mock_repo):
            result = await ctrl.get_filter_options()

        assert result["success"] is True
        assert "categories" in result["data"]

    async def test_get_article_stats(self) -> None:
        """获取统计信息。"""
        mock_repo = MagicMock()
        mock_repo.get_stats.return_value = {"total": 100}

        with patch.object(ctrl, "_article_repo", mock_repo):
            result = await ctrl.get_article_stats()

        assert result["success"] is True
        assert result["data"]["total"] == 100

    async def test_get_article_by_id_found(self) -> None:
        """根据ID获取文章（存在）。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = Article(id=1, title="测试")

        with patch.object(ctrl, "_article_repo", mock_repo):
            result = await ctrl.get_article_by_id(article_id=1)

        assert result["success"] is True
        assert result["data"]["id"] == 1

    async def test_get_article_by_id_not_found(self) -> None:
        """根据ID获取文章（不存在）抛 404。"""
        from fastapi import HTTPException

        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        with patch.object(ctrl, "_article_repo", mock_repo):
            with pytest.raises(HTTPException) as exc_info:
                await ctrl.get_article_by_id(article_id=999)

        assert exc_info.value.status_code == 404

    async def test_create_article(self) -> None:
        """创建文章。"""
        mock_repo = MagicMock()
        mock_repo.save.return_value = Article(id=1, title="新文章")

        request = ArticleCreateRequest(
            title="新文章",
            content="内容",
            source="来源",
            url="https://example.com",
        )

        with (
            patch.object(ctrl, "_article_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await ctrl.create_article(request)

        assert result["success"] is True
        mock_repo.save.assert_called_once()

    async def test_update_article_success(self) -> None:
        """更新文章成功。"""
        existing = Article(id=1, title="旧标题")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        mock_cache = MagicMock()
        request = ArticleUpdateRequest(title="新标题")

        with (
            patch.object(ctrl, "_article_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await ctrl.update_article(
                article_id=1,
                request=request,
                cache=mock_cache,
            )

        assert result["success"] is True
        # clear_namespace 被调用多次（get_articles + get_stats_endpoint），用 assert_any_call
        mock_cache.clear_namespace.assert_any_call("get_articles")
        mock_cache.clear_namespace.assert_any_call("get_stats_endpoint")
        mock_cache.delete.assert_called_with("articles_stats")

    async def test_update_article_not_found(self) -> None:
        """更新不存在的文章抛 404。"""
        from fastapi import HTTPException

        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        mock_cache = MagicMock()
        request = ArticleUpdateRequest(title="新标题")

        with (
            patch.object(ctrl, "_article_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            with pytest.raises(HTTPException) as exc_info:
                await ctrl.update_article(
                    article_id=999,
                    request=request,
                    cache=mock_cache,
                )

        assert exc_info.value.status_code == 404

    async def test_delete_article(self) -> None:
        """删除文章。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True

        with (
            patch.object(ctrl, "_article_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await ctrl.delete_article(article_id=1)

        assert result["success"] is True

    async def test_batch_delete_articles(self) -> None:
        """批量删除文章。"""
        mock_repo = MagicMock()
        mock_repo.batch_delete.return_value = 3

        request = ArticleBatchDeleteRequest(ids=[1, 2, 3])

        with (
            patch.object(ctrl, "_article_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await ctrl.batch_delete_articles(request)

        assert result["success"] is True
        assert result["deleted"] == 3


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源端点 (/api/v1/crawler/sources/*)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSourceEndpoints:
    """数据源相关 API 端点测试。"""

    async def test_list_sources(self) -> None:
        """获取数据源列表。"""
        mock_repo = MagicMock()
        sources = [DataSource(id=1, name="数据源A"), DataSource(id=2, name="数据源B")]
        mock_repo.get_all.return_value = sources

        with patch.object(ctrl, "_source_repo", mock_repo):
            result = await controllers_sources.list_sources(enabled_only=False)

        assert result["success"] is True
        assert len(result["data"]) == 2

    async def test_list_sources_enabled_only(self) -> None:
        """仅获取已启用的数据源。"""
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = []

        with patch.object(ctrl, "_source_repo", mock_repo):
            await controllers_sources.list_sources(enabled_only=True)

        mock_repo.get_all.assert_called_once_with(enabled_only=True)

    async def test_create_source(self) -> None:
        """创建数据源。"""
        mock_repo = MagicMock()
        mock_repo.save.return_value = DataSource(id=1, name="新数据源")

        request = DataSourceCreateRequest(
            name="新数据源",
            url="https://example.com",
        )

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_sources.create_source(request)

        assert result["success"] is True

    async def test_update_source_success(self) -> None:
        """更新数据源成功。"""
        existing = DataSource(id=1, name="旧名")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        request = DataSourceUpdateRequest(name="新名")

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_sources.update_source(source_id=1, request=request)

        assert result["success"] is True

    async def test_update_source_not_found(self) -> None:
        """更新不存在的数据源抛 404。"""
        from fastapi import HTTPException

        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        request = DataSourceUpdateRequest(name="新名")

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            with pytest.raises(HTTPException) as exc_info:
                await controllers_sources.update_source(source_id=999, request=request)

        assert exc_info.value.status_code == 404

    async def test_delete_source(self) -> None:
        """删除数据源。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_sources.delete_source(source_id=1)

        assert result["success"] is True

    async def test_enable_source(self) -> None:
        """启用数据源。"""
        existing = DataSource(id=1, name="数据源", enabled=False)
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_sources.enable_source(source_id=1)

        assert result["success"] is True
        assert existing.enabled is True

    async def test_enable_source_not_found(self) -> None:
        """启用不存在的数据源抛 404。"""
        from fastapi import HTTPException

        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            with pytest.raises(HTTPException) as exc_info:
                await controllers_sources.enable_source(source_id=999)

        assert exc_info.value.status_code == 404

    async def test_disable_source(self) -> None:
        """禁用数据源。"""
        existing = DataSource(id=1, name="数据源", enabled=True)
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        with (
            patch.object(ctrl, "_source_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_sources.disable_source(source_id=1)

        assert result["success"] is True
        assert existing.enabled is False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 任务端点 (/api/v1/crawler/tasks/*)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlTaskEndpoints:
    """爬取任务相关 API 端点测试。"""

    async def test_get_tasks(self) -> None:
        """获取任务列表。"""
        mock_repo = MagicMock()
        tasks = [CrawlTask(id=1, name="任务A"), CrawlTask(id=2, name="任务B")]
        mock_repo.get_all.return_value = tasks

        with patch.object(ctrl, "_task_repo", mock_repo):
            result = await controllers_tasks.get_tasks(status=None)

        assert result["success"] is True
        assert len(result["data"]) == 2

    async def test_get_tasks_with_status(self) -> None:
        """按状态获取任务列表。"""
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = []

        with patch.object(ctrl, "_task_repo", mock_repo):
            await controllers_tasks.get_tasks(status="running")

        mock_repo.get_all.assert_called_once_with(status="running")

    async def test_create_task(self) -> None:
        """创建任务。"""
        mock_repo = MagicMock()
        mock_repo.save.return_value = CrawlTask(id=1, name="新任务", source="来源")

        request = CrawlTaskCreateRequest(name="新任务", source="来源")

        with (
            patch.object(ctrl, "_task_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_tasks.create_task(request)

        assert result["success"] is True

    async def test_create_task_invalid(self) -> None:
        """创建无效任务返回失败（不抛异常）。"""
        mock_repo = MagicMock()

        request = CrawlTaskCreateRequest(name="", source="")

        with (
            patch.object(ctrl, "_task_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_tasks.create_task(request)

        assert result["success"] is False
        mock_repo.save.assert_not_called()

    async def test_update_task_status_success(self) -> None:
        """更新任务状态成功。"""
        existing = CrawlTask(id=1, name="任务", source="来源", status="pending")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        request = CrawlTaskStatusUpdateRequest(status="running")

        with (
            patch.object(ctrl, "_task_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_tasks.update_task_status(task_id=1, request=request)

        assert result["success"] is True

    async def test_update_task_status_not_found(self) -> None:
        """更新不存在的任务状态抛 404。"""
        from fastapi import HTTPException

        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        request = CrawlTaskStatusUpdateRequest(status="running")

        with (
            patch.object(ctrl, "_task_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            with pytest.raises(HTTPException) as exc_info:
                await controllers_tasks.update_task_status(task_id=999, request=request)

        assert exc_info.value.status_code == 404

    async def test_delete_task(self) -> None:
        """删除任务。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True

        with (
            patch.object(ctrl, "_task_repo", mock_repo),
            patch(
                "backend.src.shared.core.permissions.check_perm_or_raise_async",
                new_callable=AsyncMock,
            ),
        ):
            result = await controllers_tasks.delete_task(task_id=1)

        assert result["success"] is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 控制器模块结构测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestControllerModuleStructure:
    """控制器模块结构测试。"""

    def test_main_router_exists(self) -> None:
        """主路由已创建。"""
        assert hasattr(ctrl, "router")
        assert ctrl.router is not None

    def test_sources_router_exists(self) -> None:
        """数据源路由已创建。"""
        assert hasattr(controllers_sources, "router")

    def test_tasks_router_exists(self) -> None:
        """任务路由已创建。"""
        assert hasattr(controllers_tasks, "router")

    def test_repos_initialized(self) -> None:
        """模块级仓储实例已初始化。"""
        assert hasattr(ctrl, "_article_repo")
        assert hasattr(ctrl, "_task_repo")
        assert hasattr(ctrl, "_source_repo")

    def test_backward_compat_imports(self) -> None:
        """向后兼容重导出可用。"""
        assert hasattr(ctrl, "create_source")
        assert hasattr(ctrl, "delete_source")
        assert hasattr(ctrl, "enable_source")
        assert hasattr(ctrl, "disable_source")
        assert hasattr(ctrl, "list_sources")
        assert hasattr(ctrl, "update_source")
        assert hasattr(ctrl, "create_task")
        assert hasattr(ctrl, "delete_task")
        assert hasattr(ctrl, "get_tasks")
        assert hasattr(ctrl, "update_task_status")
