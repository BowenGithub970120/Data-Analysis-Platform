"""文章管理领域 - 领域服务"""

from .entities import Article, ArticleCategory, ArticleVersion


class ArticleService:
    """文章领域服务"""

    @staticmethod
    def validate_article(article: Article) -> tuple[bool, str]:
        """验证文章

        Args:
            article: 文章实体

        Returns:
            (是否有效, 错误信息)
        """
        if not article.title:
            return False, "标题不能为空"

        if not article.content:
            return False, "内容不能为空"

        valid_statuses = ["draft", "published", "archived"]
        if article.status not in valid_statuses:
            return False, f"无效的状态: {article.status}"

        return True, ""

    @staticmethod
    def can_publish(article: Article) -> tuple[bool, str]:
        """检查文章是否可以发布

        Args:
            article: 文章实体

        Returns:
            (是否可以发布, 原因)
        """
        if article.status == "published":
            return False, "文章已发布"

        if not article.title:
            return False, "标题不能为空"

        if not article.content:
            return False, "内容不能为空"

        return True, ""

    @staticmethod
    def generate_summary(content: str, max_length: int = 200) -> str:
        """生成摘要

        Args:
            content: 文章内容
            max_length: 最大长度

        Returns:
            摘要
        """
        if not content:
            return ""

        # 移除 HTML 标签
        import re

        clean_content = re.sub(r"<[^>]+>", "", content)

        # 截取指定长度
        if len(clean_content) <= max_length:
            return clean_content

        return clean_content[:max_length] + "..."

    @staticmethod
    def extract_tags(content: str) -> list[str]:
        """提取标签（简单实现，实际应使用 NLP）

        Args:
            content: 文章内容

        Returns:
            标签列表
        """
        # 这里只是一个简单实现，实际应使用 NLP 或关键词提取算法
        return []

    @staticmethod
    def calculate_read_time(content: str, words_per_minute: int = 500) -> int:
        """计算阅读时间

        Args:
            content: 文章内容
            words_per_minute: 每分钟阅读字数

        Returns:
            阅读时间（分钟）
        """
        if not content:
            return 0

        # 移除 HTML 标签
        import re

        clean_content = re.sub(r"<[^>]+>", "", content)

        # 计算中文字数（中文每个字算一个词）
        word_count = len(clean_content)
        read_time = max(1, word_count // words_per_minute)

        return read_time


class ArticleVersionService:
    """文章版本服务"""

    @staticmethod
    def create_version(article: Article, changed_by: str, change_description: str = "") -> ArticleVersion:
        """创建文章版本

        Args:
            article: 文章实体
            changed_by: 修改者
            change_description: 修改说明

        Returns:
            文章版本实体
        """
        # 这里需要从仓储获取当前版本号，但领域服务不应该依赖仓储
        # 所以版本号应该在应用服务中处理
        return ArticleVersion(
            article_id=article.id,
            version_number=1,  # 默认版本号，实际应由应用服务设置
            content=article.content,
            changed_by=changed_by,
            change_description=change_description,
        )


class ArticleCategoryService:
    """文章分类服务"""

    @staticmethod
    def validate_category(category: ArticleCategory) -> tuple[bool, str]:
        """验证分类

        Args:
            category: 分类实体

        Returns:
            (是否有效, 错误信息)
        """
        if not category.name:
            return False, "分类名称不能为空"

        return True, ""

    @staticmethod
    def can_delete(category: ArticleCategory) -> tuple[bool, str]:
        """检查分类是否可以删除

        Args:
            category: 分类实体

        Returns:
            (是否可以删除, 原因)
        """
        if not category.enabled:
            return False, "分类已禁用"

        return True, ""

    @staticmethod
    def get_subcategories(category_id: int, all_categories: list[ArticleCategory]) -> list[ArticleCategory]:
        """获取子分类

        Args:
            category_id: 分类ID
            all_categories: 所有分类列表

        Returns:
            子分类列表
        """
        return [cat for cat in all_categories if cat.parent_id == category_id]
