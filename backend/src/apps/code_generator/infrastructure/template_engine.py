"""代码生成器上下文 - Jinja2 模板引擎"""

import logging
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..domain.entities import GenConfig

logger = logging.getLogger(__name__)

_TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


class TemplateEngine:
    """Jinja2 模板引擎"""

    def __init__(self, templates_dir: Path | None = None) -> None:
        tpl_dir = templates_dir or _TEMPLATES_DIR
        self._env = Environment(
            loader=FileSystemLoader(str(tpl_dir)),
            autoescape=select_autoescape(default=False),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )

    def render(
        self,
        config: GenConfig,
        template_type: str,
        template_name: str,
    ) -> str:
        """渲染单个模板"""
        tpl_path = f"{template_type}/{template_name}"
        try:
            template = self._env.get_template(tpl_path)
        except Exception as _exc:
            logger.warning("Template not found: %s", tpl_path)
            return ""

        context = self._build_context(config)
        return template.render(**context)

    def render_all(
        self,
        config: GenConfig,
        template_type: str = "fastapi",
        preview: bool = False,
    ) -> dict[str, str]:
        """渲染所有模板，返回 {文件路径: 代码内容}"""
        from ..domain.value_objects import TemplateName

        template_names = TemplateName.get_template_names(template_type)
        results: dict[str, str] = {}

        for tpl_name in template_names:
            code = self.render(config, template_type, tpl_name)
            if code:
                file_path = self._get_output_path(
                    config.module_name or config.class_name.lower(),
                    template_type,
                    tpl_name,
                )
                results[file_path] = code

        return results

    def _build_context(self, config: GenConfig) -> dict[str, Any]:
        """构建模板上下文"""
        class_name = config.class_name
        lower_name = config.table_name.replace("_", " ")
        module_name = config.module_name
        business_name = config.business_name
        table_name = config.table_name
        table_comment = config.table_comment
        author = config.author or "CodeGen"

        columns = config.columns
        pk_column = next((c for c in columns if c.is_pk), None)
        non_pk_columns = [c for c in columns if not c.is_pk]

        from ..domain.value_objects import FieldType

        col_type_map = {}
        for c in columns:
            ft = FieldType.from_db_type(c.column_type)
            col_type_map[c.column_name] = {
                "pythonType": ft.python_type,
                "tsType": ft.ts_type,
            }

        return {
            "class_name": class_name,
            "lower_name": lower_name,
            "module_name": module_name,
            "business_name": business_name,
            "table_name": table_name,
            "table_comment": table_comment,
            "author": author,
            "columns": columns,
            "pk_column": pk_column,
            "non_pk_columns": non_pk_columns,
            "col_type_map": col_type_map,
        }

    @staticmethod
    def _get_output_path(module_name: str, template_type: str, template_name: str) -> str:
        """根据模板名生成输出文件路径"""
        if template_type == "fastapi":
            if template_name.startswith("domain__"):
                suffix = template_name.replace("domain__", "", 1)
                return f"src/apps/{module_name}/domain/{suffix}"
            if template_name.startswith("application__"):
                suffix = template_name.replace("application__", "", 1)
                return f"src/apps/{module_name}/application/{suffix}"
            if template_name.startswith("infrastructure__"):
                suffix = template_name.replace("infrastructure__", "", 1)
                return f"src/apps/{module_name}/infrastructure/{suffix}"
            if template_name.startswith("api__"):
                suffix = template_name.replace("api__", "", 1)
                return f"src/apps/{module_name}/api/{suffix}"
            if template_name.startswith("module__"):
                suffix = template_name.replace("module__", "", 1)
                return f"src/apps/{module_name}/{suffix}"
            return f"src/apps/{module_name}/{template_name}"
        else:
            return f"src/views/{module_name}/{template_name}"
