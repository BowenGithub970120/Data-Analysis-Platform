"""文章管理领域 - 命令处理器"""

from typing import Any

from ..domain.entities import Article, ArticleCategory, ArticleVersion
from ..domain.repositories import ArticleCategoryRepository, ArticleRepository, ArticleVersionRepository
from ..domain.services import ArticleCategoryService, ArticleService
from .commands import (
    ArchiveArticleCommand,
    CreateArticleCommand,
    CreateCategoryCommand,
    DeleteArticleCommand,
    DeleteCategoryCommand,
    DisableCategoryCommand,
    EnableCategoryCommand,
    PublishArticleCommand,
    UpdateArticleCommand,
    UpdateCategoryCommand,
)


class ArticleCommandHandler:
    """文章命令处理器"""

    def __init__(self, article_repo: ArticleRepository, version_repo: ArticleVersionRepository | None = None):
        self._article_repo = article_repo
        self._version_repo = version_repo

    def handle_create(self, command: CreateArticleCommand) -> dict[str, Any]:
        """处理创建文章命令"""
        article = Article(
            title=command.title,
            content=command.content,
            summary=command.summary or ArticleService.generate_summary(command.content),
            cover=command.cover,
            category=command.category,
            tags=command.tags or [],
            author=command.author,
            source=command.source,
        )

        valid, error = ArticleService.validate_article(article)
        if not valid:
            return {"success": False, "code": 400, "message": error, "error": error}

        saved_article = self._article_repo.save(article)
        return {
            "success": True,
            "code": 200,
            "message": "创建成功",
            "data": saved_article.to_dict(),
        }

    def handle_update(self, command: UpdateArticleCommand) -> dict[str, Any]:
        """处理更新文章命令"""
        article = self._article_repo.get_by_id(command.article_id)
        if not article:
            return {"success": False, "code": 400, "message": "文章不存在", "error": "文章不存在"}

        # 创建版本记录
        if self._version_repo and command.content is not None:
            latest_version = self._version_repo.get_latest_version(command.article_id)
            version_number = (latest_version.version_number + 1) if latest_version else 1
            version = ArticleVersion(
                article_id=article.id,
                version_number=version_number,
                content=article.content,
            )
            self._version_repo.save(version)

        # 更新文章
        article.update_content(
            title=command.title or "",
            content=command.content or "",
            summary=command.summary,
            cover=command.cover,
            category=command.category,
            tags=command.tags,
            author=command.author or "",
            source=command.source or "",
        )

        valid, error = ArticleService.validate_article(article)
        if not valid:
            return {"success": False, "code": 400, "message": error, "error": error}

        saved_article = self._article_repo.save(article)
        return {
            "success": True,
            "code": 200,
            "message": "更新成功",
            "data": saved_article.to_dict(),
        }

    def handle_publish(self, command: PublishArticleCommand) -> dict[str, Any]:
        """处理发布文章命令"""
        article = self._article_repo.get_by_id(command.article_id)
        if not article:
            return {"success": False, "code": 400, "message": "文章不存在", "error": "文章不存在"}

        can_publish, reason = ArticleService.can_publish(article)
        if not can_publish:
            return {"success": False, "code": 400, "message": reason, "error": reason}

        article.publish()
        saved_article = self._article_repo.save(article)
        return {
            "success": True,
            "code": 200,
            "message": "发布成功",
            "data": saved_article.to_dict(),
        }

    def handle_archive(self, command: ArchiveArticleCommand) -> dict[str, Any]:
        """处理归档文章命令"""
        article = self._article_repo.get_by_id(command.article_id)
        if not article:
            return {"success": False, "code": 400, "message": "文章不存在", "error": "文章不存在"}

        article.archive()
        saved_article = self._article_repo.save(article)
        return {
            "success": True,
            "code": 200,
            "message": "归档成功",
            "data": saved_article.to_dict(),
        }

    def handle_delete(self, command: DeleteArticleCommand) -> dict[str, Any]:
        """处理删除文章命令"""
        # 删除文章的所有版本
        if self._version_repo:
            self._version_repo.delete_by_article_id(command.article_id)

        deleted = self._article_repo.delete(command.article_id)
        return {"success": deleted, "code": 200 if deleted else 400, "message": "删除成功" if deleted else "删除失败"}


class CategoryCommandHandler:
    """分类命令处理器"""

    def __init__(self, category_repo: ArticleCategoryRepository):
        self._category_repo = category_repo

    def handle_create(self, command: CreateCategoryCommand) -> dict[str, Any]:
        """处理创建分类命令"""
        # 检查名称是否已存在
        existing = self._category_repo.get_by_name(command.name)
        if existing:
            return {"success": False, "code": 400, "message": "分类名称已存在", "error": "分类名称已存在"}

        category = ArticleCategory(
            name=command.name,
            description=command.description,
            parent_id=command.parent_id,
            sort_order=command.sort_order,
        )

        valid, error = ArticleCategoryService.validate_category(category)
        if not valid:
            return {"success": False, "code": 400, "message": error, "error": error}

        saved_category = self._category_repo.save(category)
        return {
            "success": True,
            "code": 200,
            "message": "创建成功",
            "data": saved_category.to_dict(),
        }

    def handle_update(self, command: UpdateCategoryCommand) -> dict[str, Any]:
        """处理更新分类命令"""
        category = self._category_repo.get_by_id(command.category_id)
        if not category:
            return {"success": False, "code": 400, "message": "分类不存在", "error": "分类不存在"}

        if command.name is not None:
            # 检查新名称是否与其他分类冲突
            existing = self._category_repo.get_by_name(command.name)
            if existing and existing.id != command.category_id:
                return {"success": False, "code": 400, "message": "分类名称已存在", "error": "分类名称已存在"}
            category.name = command.name

        if command.description is not None:
            category.description = command.description
        if command.parent_id is not None:
            category.parent_id = command.parent_id
        if command.sort_order is not None:
            category.sort_order = command.sort_order
        if command.enabled is not None:
            if command.enabled:
                category.enable()
            else:
                category.disable()

        valid, error = ArticleCategoryService.validate_category(category)
        if not valid:
            return {"success": False, "code": 400, "message": error, "error": error}

        saved_category = self._category_repo.save(category)
        return {
            "success": True,
            "code": 200,
            "message": "更新成功",
            "data": saved_category.to_dict(),
        }

    def handle_delete(self, command: DeleteCategoryCommand) -> dict[str, Any]:
        """处理删除分类命令"""
        category = self._category_repo.get_by_id(command.category_id)
        if not category:
            return {"success": False, "code": 400, "message": "分类不存在", "error": "分类不存在"}

        can_delete, reason = ArticleCategoryService.can_delete(category)
        if not can_delete:
            return {"success": False, "code": 400, "message": reason, "error": reason}

        deleted = self._category_repo.delete(command.category_id)
        return {"success": deleted, "code": 200 if deleted else 400, "message": "删除成功" if deleted else "删除失败"}

    def handle_enable(self, command: EnableCategoryCommand) -> dict[str, Any]:
        """处理启用分类命令"""
        category = self._category_repo.get_by_id(command.category_id)
        if not category:
            return {"success": False, "code": 400, "message": "分类不存在", "error": "分类不存在"}

        category.enable()
        saved_category = self._category_repo.save(category)
        return {
            "success": True,
            "code": 200,
            "message": "启用成功",
            "data": saved_category.to_dict(),
        }

    def handle_disable(self, command: DisableCategoryCommand) -> dict[str, Any]:
        """处理禁用分类命令"""
        category = self._category_repo.get_by_id(command.category_id)
        if not category:
            return {"success": False, "code": 400, "message": "分类不存在", "error": "分类不存在"}

        category.disable()
        saved_category = self._category_repo.save(category)
        return {
            "success": True,
            "code": 200,
            "message": "禁用成功",
            "data": saved_category.to_dict(),
        }
