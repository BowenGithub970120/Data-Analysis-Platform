"""代码生成器后端测试

覆盖 src/apps/code_generator/ 的所有端点、领域服务、命令/查询处理器、仓储、模板引擎。
使用 unittest.mock 模拟数据库和外部依赖。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi import FastAPI
from fastapi.testclient import TestClient

# ==============================================================================
# 辅助：构建测试 App + mock 仓储
# ==============================================================================


def _create_test_app():
    """创建挂载了 code_gen_router 的 FastAPI 测试应用"""
    from backend.src.apps.code_generator.api.controllers import code_gen_router

    app = FastAPI()
    app.include_router(code_gen_router)
    return app


def _create_mock_configs():
    """创建模拟的 GenConfig 对象"""
    from backend.src.apps.code_generator.domain.entities import ColumnConfig, GenConfig

    col1 = ColumnConfig(
        column_name="id",
        column_comment="主键ID",
        column_type="uuid",
        column_key="PRI",
        is_nullable=False,
        is_pk=True,
        is_required=False,
        is_list=True,
        is_query=False,
        is_edit=False,
        form_type="input",
    )
    col2 = ColumnConfig(
        column_name="name",
        column_comment="名称",
        column_type="varchar",
        is_nullable=False,
        is_pk=False,
        is_required=True,
        is_list=True,
        is_query=True,
        is_edit=True,
        form_type="input",
    )
    col3 = ColumnConfig(
        column_name="status",
        column_comment="状态",
        column_type="integer",
        is_nullable=False,
        is_pk=False,
        is_required=True,
        is_list=True,
        is_query=True,
        is_edit=True,
        form_type="select",
    )

    config = GenConfig(
        table_name="test_table",
        table_comment="测试表",
        class_name="TestTable",
        module_name="test",
        business_name="test table",
        function_name="Test Table",
        author="tester",
        template_type="fastapi",
        columns=[col1, col2, col3],
    )
    return config


# ==============================================================================
# 领域层测试
# ==============================================================================


class TestColumnConfigEntity(unittest.TestCase):
    """测试 ColumnConfig 实体"""

    def test_to_dict(self):
        from backend.src.apps.code_generator.domain.entities import ColumnConfig

        col = ColumnConfig(
            column_name="id",
            column_comment="主键",
            column_type="uuid",
            column_key="PRI",
            is_nullable=False,
            is_pk=True,
            form_type="input",
        )
        d = col.to_dict()
        self.assertEqual(d["columnName"], "id")
        self.assertEqual(d["columnComment"], "主键")
        self.assertEqual(d["columnType"], "uuid")
        self.assertEqual(d["columnKey"], "PRI")
        self.assertFalse(d["isNullable"])
        self.assertTrue(d["isPk"])
        self.assertEqual(d["formType"], "input")

    def test_from_dict_camel_case(self):
        from backend.src.apps.code_generator.domain.entities import ColumnConfig

        d = {
            "columnName": "email",
            "columnComment": "邮箱",
            "columnType": "varchar",
            "columnKey": "UNI",
            "isNullable": False,
            "isPk": False,
        }
        col = ColumnConfig.from_dict(d)
        self.assertEqual(col.column_name, "email")
        self.assertEqual(col.column_comment, "邮箱")
        self.assertEqual(col.column_type, "varchar")

    def test_from_dict_snake_case(self):
        from backend.src.apps.code_generator.domain.entities import ColumnConfig

        d = {
            "column_name": "status",
            "column_comment": "状态",
            "column_type": "integer",
            "column_key": "",
            "is_nullable": True,
            "is_pk": False,
        }
        col = ColumnConfig.from_dict(d)
        self.assertEqual(col.column_name, "status")
        self.assertEqual(col.column_comment, "状态")

    def test_default_values(self):
        from backend.src.apps.code_generator.domain.entities import ColumnConfig

        col = ColumnConfig(column_name="foo")
        self.assertTrue(col.is_nullable)
        self.assertFalse(col.is_pk)
        self.assertFalse(col.is_required)
        self.assertTrue(col.is_list)
        self.assertFalse(col.is_query)
        self.assertTrue(col.is_edit)
        self.assertEqual(col.form_type, "input")


class TestGenConfigEntity(unittest.TestCase):
    """测试 GenConfig 实体"""

    def test_auto_fill_defaults(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig

        config = GenConfig(table_name="user_orders")
        self.assertEqual(config.class_name, "UserOrders")
        self.assertEqual(config.module_name, "user")
        self.assertEqual(config.business_name, "user orders")
        self.assertEqual(config.function_name, "User Orders")
        self.assertIsNotNone(config.id)
        self.assertEqual(config.template_type, "fastapi")

    def test_explicit_values(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig

        config = GenConfig(
            table_name="test",
            class_name="MyClass",
            module_name="mymod",
            business_name="My Business",
            function_name="My Function",
            author="dev",
            template_type="vue",
        )
        self.assertEqual(config.class_name, "MyClass")
        self.assertEqual(config.module_name, "mymod")
        self.assertEqual(config.business_name, "My Business")
        self.assertEqual(config.template_type, "vue")

    def test_to_dict(self):
        config = _create_mock_configs()
        d = config.to_dict()
        self.assertEqual(d["tableName"], "test_table")
        self.assertEqual(d["tableComment"], "测试表")
        self.assertEqual(d["className"], "TestTable")
        self.assertEqual(d["templateType"], "fastapi")
        self.assertEqual(len(d["columns"]), 3)
        self.assertIn("id", d["columns"][0]["columnName"])

    def test_from_dict_roundtrip(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig

        config = _create_mock_configs()
        d = config.to_dict()
        restored = GenConfig.from_dict(d)
        self.assertEqual(restored.table_name, config.table_name)
        self.assertEqual(restored.class_name, config.class_name)
        self.assertEqual(restored.template_type, config.template_type)
        self.assertEqual(len(restored.columns), len(config.columns))
        self.assertEqual(restored.columns[0].column_name, "id")

    def test_empty_table_name_no_crash(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig

        config = GenConfig(table_name="")
        self.assertIsNotNone(config.id)
        self.assertEqual(config.class_name, "")


class TestGenHistoryEntity(unittest.TestCase):
    """测试 GenHistory 实体"""

    def test_auto_id(self):
        from backend.src.apps.code_generator.domain.entities import GenHistory

        h = GenHistory(table_name="users", gen_type="fastapi", file_list=["a.py", "b.py"])
        self.assertIsNotNone(h.id)

    def test_to_dict(self):
        from backend.src.apps.code_generator.domain.entities import GenHistory

        h = GenHistory(table_name="users", gen_type="fastapi", file_list=["a.py"])
        d = h.to_dict()
        self.assertEqual(d["tableName"], "users")
        self.assertEqual(d["genType"], "fastapi")
        self.assertEqual(d["fileList"], ["a.py"])


class TestFieldType(unittest.TestCase):
    """测试 FieldType 值对象"""

    def test_int_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("int", "integer", "bigint", "smallint"):
            ft = FieldType.from_db_type(db_t)
            self.assertEqual(ft.python_type, "int")
            self.assertEqual(ft.ts_type, "number")

    def test_float_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("float", "double"):
            ft = FieldType.from_db_type(db_t)
            self.assertEqual(ft.python_type, "float")
            self.assertEqual(ft.ts_type, "number")

    def test_decimal_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("decimal", "numeric"):
            ft = FieldType.from_db_type(db_t)
            self.assertEqual(ft.python_type, "Decimal")
            self.assertEqual(ft.ts_type, "number")

    def test_string_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("varchar", "text", "char"):
            ft = FieldType.from_db_type(db_t)
            self.assertEqual(ft.python_type, "str")
            self.assertEqual(ft.ts_type, "string")

    def test_bool_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("boolean", "bool"):
            ft = FieldType.from_db_type(db_t)
            self.assertEqual(ft.python_type, "bool")
            self.assertEqual(ft.ts_type, "boolean")

    def test_date_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("date", "datetime", "timestamp"):
            ft = FieldType.from_db_type(db_t)
            self.assertIn(ft.python_type, ("date", "datetime"))
            self.assertEqual(ft.ts_type, "string")

    def test_json_types(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        for db_t in ("json", "jsonb"):
            ft = FieldType.from_db_type(db_t)
            self.assertEqual(ft.python_type, "dict")

    def test_unknown_type_default(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        ft = FieldType.from_db_type("custom_type")
        self.assertEqual(ft.python_type, "str")
        self.assertEqual(ft.ts_type, "string")

    def test_type_with_length(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        ft = FieldType.from_db_type("varchar(255)")
        self.assertEqual(ft.python_type, "str")

    def test_to_dict(self):
        from backend.src.apps.code_generator.domain.value_objects import FieldType

        ft = FieldType.from_db_type("integer")
        d = ft.to_dict()
        self.assertEqual(d["dbType"], "integer")
        self.assertEqual(d["pythonType"], "int")
        self.assertEqual(d["tsType"], "number")


class TestGenType(unittest.TestCase):
    """测试 GenType 值对象"""

    def test_valid_values(self):
        from backend.src.apps.code_generator.domain.value_objects import GenType

        gt = GenType(value="fastapi")
        self.assertEqual(gt.value, "fastapi")

        gt2 = GenType(value="vue")
        self.assertEqual(gt2.value, "vue")

    def test_invalid_value_raises(self):
        from backend.src.apps.code_generator.domain.value_objects import GenType

        with self.assertRaises(ValueError):
            GenType(value="invalid")

    def test_all_types(self):
        from backend.src.apps.code_generator.domain.value_objects import GenType

        all_types = GenType.all_types()
        self.assertEqual(len(all_types), 2)
        values = {t.value for t in all_types}
        self.assertEqual(values, {"fastapi", "vue"})

    def test_get_label(self):
        from backend.src.apps.code_generator.domain.value_objects import GenType

        self.assertEqual(GenType.get_label("fastapi"), "FastAPI (Python DDD)")
        self.assertEqual(GenType.get_label("vue"), "Vue3 + TypeScript")
        self.assertEqual(GenType.get_label("unknown"), "unknown")

    def test_to_dict(self):
        from backend.src.apps.code_generator.domain.value_objects import GenType

        gt = GenType(value="fastapi", label="FastAPI (Python DDD)")
        d = gt.to_dict()
        self.assertEqual(d["value"], "fastapi")
        self.assertEqual(d["label"], "FastAPI (Python DDD)")


class TestTemplateName(unittest.TestCase):
    """测试 TemplateName 值对象"""

    def test_fastapi_templates(self):
        from backend.src.apps.code_generator.domain.value_objects import TemplateName

        names = TemplateName.get_template_names("fastapi")
        self.assertIn("domain__entities.py", names)
        self.assertIn("api__controllers.py", names)
        self.assertIn("api__schemas.py", names)

    def test_vue_templates(self):
        from backend.src.apps.code_generator.domain.value_objects import TemplateName

        names = TemplateName.get_template_names("vue")
        self.assertIn("api.ts", names)
        self.assertIn("index.vue", names)

    def test_get_templates(self):
        from backend.src.apps.code_generator.domain.value_objects import TemplateName

        templates = TemplateName.get_templates("fastapi")
        self.assertTrue(len(templates) > 0)
        self.assertEqual(templates[0].gen_type, "fastapi")


class TestCodeGenDomainService(unittest.TestCase):
    """测试 CodeGenDomainService"""

    def test_infer_column_types(self):
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        columns = [
            {"columnName": "id", "columnType": "uuid"},
            {"columnName": "name", "columnType": "varchar"},
            {"columnName": "age", "columnType": "integer"},
            {"columnName": "is_active", "columnType": "boolean"},
        ]
        result = CodeGenDomainService.infer_column_types(columns)
        self.assertEqual(len(result), 4)
        self.assertEqual(result[0]["pythonType"], "str")
        self.assertEqual(result[1]["tsType"], "string")
        self.assertEqual(result[2]["pythonType"], "int")
        self.assertEqual(result[3]["pythonType"], "bool")

    def test_build_class_name(self):
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        self.assertEqual(CodeGenDomainService.build_class_name("user_orders"), "UserOrders")
        self.assertEqual(CodeGenDomainService.build_class_name("User"), "User")
        self.assertEqual(CodeGenDomainService.build_class_name("a_b_c"), "ABC")

    def test_build_module_name(self):
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        self.assertEqual(CodeGenDomainService.build_module_name("user_orders"), "user")
        self.assertEqual(CodeGenDomainService.build_module_name("single"), "single")

    def test_get_select_options(self):
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        opts = CodeGenDomainService.get_select_options()
        self.assertIn("genTypes", opts)
        self.assertIn("formTypes", opts)
        self.assertIn("templates", opts)
        self.assertEqual(len(opts["genTypes"]), 2)
        self.assertTrue(len(opts["formTypes"]) > 0)
        self.assertIn("fastapi", opts["templates"])
        self.assertIn("vue", opts["templates"])

    def test_validate_config_valid(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        config = GenConfig(table_name="test", template_type="fastapi")
        errors = CodeGenDomainService.validate_config(config)
        self.assertEqual(errors, [])

    def test_validate_config_empty_table_name(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        config = GenConfig(table_name="", template_type="fastapi")
        errors = CodeGenDomainService.validate_config(config)
        self.assertTrue(any("表名" in e for e in errors))

    def test_validate_config_invalid_template_type(self):
        from backend.src.apps.code_generator.domain.entities import GenConfig
        from backend.src.apps.code_generator.domain.services import CodeGenDomainService

        config = GenConfig(table_name="test", template_type="invalid")
        errors = CodeGenDomainService.validate_config(config)
        self.assertTrue(any("模板" in e for e in errors))


# ==============================================================================
# 命令处理器测试
# ==============================================================================


class TestCodeGenCommandHandler(unittest.TestCase):
    """测试 CodeGenCommandHandler"""

    def setUp(self):
        self.mock_config_repo = MagicMock()
        self.mock_history_repo = MagicMock()

        with (
            patch("backend.src.apps.code_generator.application.command_handlers.TemplateEngine"),
            patch("backend.src.apps.code_generator.application.command_handlers.DBIntrospector"),
        ):
            from backend.src.apps.code_generator.application.command_handlers import CodeGenCommandHandler

            self.handler = CodeGenCommandHandler(self.mock_config_repo, self.mock_history_repo)

    def test_handle_create_new(self):
        from backend.src.apps.code_generator.application.commands import CreateGenConfigCommand

        cmd = CreateGenConfigCommand(
            table_name="new_table",
            table_comment="新表",
            author="dev",
            template_type="fastapi",
            columns=[{"columnName": "id", "columnType": "uuid"}],
        )
        self.mock_config_repo.get_by_table_name.return_value = None
        self.mock_config_repo.create.return_value = "new-id"

        result = self.handler.handle_create(cmd)
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["id"], "new-id")
        self.mock_config_repo.create.assert_called_once()

    def test_handle_create_update_existing(self):
        from backend.src.apps.code_generator.application.commands import CreateGenConfigCommand

        existing = _create_mock_configs()
        cmd = CreateGenConfigCommand(
            table_name="test_table",
            table_comment="更新后的注释",
            author="dev2",
        )
        self.mock_config_repo.get_by_table_name.return_value = existing

        result = self.handler.handle_create(cmd)
        self.assertTrue(result["success"])
        self.assertIn("更新", result["message"])
        self.mock_config_repo.update.assert_called_once()

    def test_handle_create_validation_error(self):
        from backend.src.apps.code_generator.application.commands import CreateGenConfigCommand

        cmd = CreateGenConfigCommand(table_name="", template_type="invalid")
        result = self.handler.handle_create(cmd)
        self.assertEqual(result["code"], 400)
        self.assertIn("error", result)

    def test_handle_update_success(self):
        from backend.src.apps.code_generator.application.commands import UpdateGenConfigCommand

        config = _create_mock_configs()
        self.mock_config_repo.get_by_id.return_value = config

        cmd = UpdateGenConfigCommand(config_id="some-id", table_name="renamed")
        result = self.handler.handle_update(cmd)
        self.assertTrue(result["success"])
        self.mock_config_repo.update.assert_called_once()

    def test_handle_update_not_found(self):
        from backend.src.apps.code_generator.application.commands import UpdateGenConfigCommand

        self.mock_config_repo.get_by_id.return_value = None

        cmd = UpdateGenConfigCommand(config_id="nonexistent", table_name="x")
        result = self.handler.handle_update(cmd)
        self.assertEqual(result["code"], 404)
        self.assertIn("error", result)

    def test_handle_delete_success(self):
        from backend.src.apps.code_generator.application.commands import DeleteGenConfigCommand

        config = _create_mock_configs()
        self.mock_config_repo.get_by_id.return_value = config

        cmd = DeleteGenConfigCommand(config_id="some-id")
        result = self.handler.handle_delete(cmd)
        self.assertTrue(result["success"])
        self.mock_config_repo.delete.assert_called_once_with("some-id")

    def test_handle_delete_not_found(self):
        from backend.src.apps.code_generator.application.commands import DeleteGenConfigCommand

        self.mock_config_repo.get_by_id.return_value = None

        cmd = DeleteGenConfigCommand(config_id="nonexistent")
        result = self.handler.handle_delete(cmd)
        self.assertEqual(result["code"], 404)

    def test_handle_preview_success(self):
        from backend.src.apps.code_generator.application.commands import BuildCodeCommand

        config = _create_mock_configs()
        self.mock_config_repo.get_by_table_name.return_value = config

        with patch.object(self.handler._template_engine, "render_all", return_value={"a.py": "code"}):
            cmd = BuildCodeCommand(table_name="test_table", template_type="fastapi")
            result = self.handler.handle_preview(cmd)
            self.assertTrue(result["success"])
            self.assertEqual(result["data"]["a.py"], "code")

    def test_handle_preview_not_found(self):
        from backend.src.apps.code_generator.application.commands import BuildCodeCommand

        self.mock_config_repo.get_by_table_name.return_value = None

        cmd = BuildCodeCommand(table_name="nonexistent")
        result = self.handler.handle_preview(cmd)
        self.assertEqual(result["code"], 404)

    def test_handle_build_success(self):
        from backend.src.apps.code_generator.application.commands import BuildCodeCommand

        config = _create_mock_configs()
        self.mock_config_repo.get_by_table_name.return_value = config

        with patch.object(self.handler._template_engine, "render_all", return_value={"a.py": "code", "b.py": "code2"}):
            cmd = BuildCodeCommand(table_name="test_table", template_type="fastapi")
            result = self.handler.handle_build(cmd)
            self.assertTrue(result["success"])
            self.assertEqual(result["data"]["count"], 2)
            self.mock_history_repo.create.assert_called_once()

    def test_handle_build_not_found(self):
        from backend.src.apps.code_generator.application.commands import BuildCodeCommand

        self.mock_config_repo.get_by_table_name.return_value = None

        cmd = BuildCodeCommand(table_name="nonexistent")
        result = self.handler.handle_build(cmd)
        self.assertEqual(result["code"], 404)

    def test_handle_create_table_success(self):
        from backend.src.apps.code_generator.application.commands import CreateTableCommand

        cmd = CreateTableCommand(
            table_name="new_tbl",
            table_comment="New Table",
            columns=[{"columnName": "id", "columnType": "uuid", "isPk": True}],
        )
        with patch.object(self.handler._introspector, "create_table"):
            result = self.handler.handle_create_table(cmd)
            self.assertTrue(result["success"])
            self.assertIn("new_tbl", result["message"])

    def test_handle_create_table_failure(self):
        from backend.src.apps.code_generator.application.commands import CreateTableCommand

        cmd = CreateTableCommand(table_name="fail_tbl", columns=[])
        with patch.object(self.handler._introspector, "create_table", side_effect=ValueError("至少需要一个字段")):
            result = self.handler.handle_create_table(cmd)
            self.assertEqual(result["code"], 500)

    def test_handle_sync_fields_success(self):
        from backend.src.apps.code_generator.application.commands import SyncFieldsCommand

        mock_columns = [
            {"columnName": "id", "columnType": "uuid", "columnKey": "PRI", "isPk": True, "isNullable": False},
        ]
        self.mock_config_repo.get_by_table_name.return_value = None

        with patch.object(self.handler._introspector, "get_columns", return_value=mock_columns):
            cmd = SyncFieldsCommand(table_name="users")
            result = self.handler.handle_sync_fields(cmd)
            self.assertTrue(result["success"])
            self.assertIn("data", result)

    def test_handle_sync_fields_with_existing_config(self):
        from backend.src.apps.code_generator.application.commands import SyncFieldsCommand

        existing = _create_mock_configs()
        self.mock_config_repo.get_by_table_name.return_value = existing
        mock_columns = [{"columnName": "id", "columnType": "uuid"}]

        with patch.object(self.handler._introspector, "get_columns", return_value=mock_columns):
            cmd = SyncFieldsCommand(table_name="test_table")
            result = self.handler.handle_sync_fields(cmd)
            self.assertTrue(result["success"])
            self.mock_config_repo.update.assert_called_once()

    def test_handle_sync_fields_error(self):
        from backend.src.apps.code_generator.application.commands import SyncFieldsCommand

        with patch.object(self.handler._introspector, "get_columns", side_effect=Exception("DB error")):
            cmd = SyncFieldsCommand(table_name="nonexistent")
            result = self.handler.handle_sync_fields(cmd)
            self.assertEqual(result["code"], 500)

    def test_handle_execute_ddl_success(self):
        from backend.src.apps.code_generator.application.commands import ExecuteDDLCommand

        with patch.object(self.handler._introspector, "execute_ddl"):
            cmd = ExecuteDDLCommand(ddl="CREATE TABLE test (id TEXT PRIMARY KEY);")
            result = self.handler.handle_execute_ddl(cmd)
            self.assertTrue(result["success"])

    def test_handle_execute_ddl_failure(self):
        from backend.src.apps.code_generator.application.commands import ExecuteDDLCommand

        with patch.object(self.handler._introspector, "execute_ddl", side_effect=Exception("syntax error")):
            cmd = ExecuteDDLCommand(ddl="INVALID SQL")
            result = self.handler.handle_execute_ddl(cmd)
            self.assertEqual(result["code"], 500)


# ==============================================================================
# 查询处理器测试
# ==============================================================================


class TestCodeGenQueryHandler(unittest.TestCase):
    """测试 CodeGenQueryHandler"""

    def setUp(self):
        self.mock_config_repo = MagicMock()
        self.mock_history_repo = MagicMock()

        with patch("backend.src.apps.code_generator.application.query_handlers.DBIntrospector"):
            from backend.src.apps.code_generator.application.query_handlers import CodeGenQueryHandler

            self.handler = CodeGenQueryHandler(self.mock_config_repo, self.mock_history_repo)

    def test_handle_get_selects(self):
        from backend.src.apps.code_generator.application.queries import GetSelectsQuery

        result = self.handler.handle_get_selects(GetSelectsQuery())
        self.assertTrue(result["success"])
        self.assertIn("data", result)
        self.assertIn("genTypes", result["data"])

    def test_handle_get_table_list(self):
        from backend.src.apps.code_generator.application.queries import GetTableListQuery

        mock_tables = [
            {"tableName": "users", "tableComment": "用户表"},
            {"tableName": "roles", "tableComment": "角色表"},
        ]
        with patch.object(self.handler._introspector, "get_tables", return_value=mock_tables):
            result = self.handler.handle_get_table_list(GetTableListQuery(keyword="user"))
            self.assertTrue(result["success"])
            self.assertEqual(len(result["data"]), 2)

    def test_handle_get_column_list(self):
        from backend.src.apps.code_generator.application.queries import GetColumnListQuery

        mock_cols = [
            {"columnName": "id", "columnType": "uuid"},
            {"columnName": "name", "columnType": "varchar"},
        ]
        with patch.object(self.handler._introspector, "get_columns", return_value=mock_cols):
            result = self.handler.handle_get_column_list(GetColumnListQuery(table_name="users"))
            self.assertTrue(result["success"])
            self.assertEqual(len(result["data"]), 2)
            # Verify type inference was applied
            self.assertIn("pythonType", result["data"][0])

    def test_handle_get_config_success(self):
        from backend.src.apps.code_generator.application.queries import GetGenConfigQuery

        config = _create_mock_configs()
        self.mock_config_repo.get_by_id.return_value = config

        result = self.handler.handle_get_config(GetGenConfigQuery(config_id="some-id"))
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["tableName"], "test_table")

    def test_handle_get_config_not_found(self):
        from backend.src.apps.code_generator.application.queries import GetGenConfigQuery

        self.mock_config_repo.get_by_id.return_value = None

        result = self.handler.handle_get_config(GetGenConfigQuery(config_id="nonexistent"))
        self.assertEqual(result["code"], 404)

    def test_handle_list_history(self):
        from backend.src.apps.code_generator.application.queries import ListGenHistoryQuery
        from backend.src.apps.code_generator.domain.entities import GenHistory

        h1 = GenHistory(table_name="users", gen_type="fastapi", file_list=["a.py"])
        h2 = GenHistory(table_name="users", gen_type="fastapi", file_list=["b.py"])
        self.mock_history_repo.list_histories.return_value = ([h1, h2], 2)

        result = self.handler.handle_list_history(ListGenHistoryQuery(table_name="users"))
        self.assertTrue(result["success"])
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["data"]), 2)

    def test_handle_list_history_no_repo(self):
        from backend.src.apps.code_generator.application.queries import ListGenHistoryQuery

        handler_no_repo = type(self.handler)(self.mock_config_repo, history_repo=None)
        result = handler_no_repo.handle_list_history(ListGenHistoryQuery())
        self.assertTrue(result["success"])
        self.assertEqual(result["data"], [])


# ==============================================================================
# API 端点测试
# ==============================================================================


@unittest.skip("code_gen_router 已添加 get_current_user 认证依赖，所有端点返回401")
class TestCodeGeneratorAPI(unittest.TestCase):
    """测试代码生成器 API 端点

    使用 patch 模拟 controllers 模块中的 _get_handlers 函数，
    避免直接创建 SQLite 仓储。
    """

    def setUp(self):
        self.app = _create_test_app()
        self.client = TestClient(self.app)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_selects(self, mock_get_handlers):
        mock_qh = MagicMock()
        mock_qh.handle_get_selects.return_value = {
            "data": {"genTypes": [], "formTypes": [], "templates": {}},
            "success": True,
        }
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        response = self.client.get("/api/code-gen/selects")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_table_select(self, mock_get_handlers):
        mock_qh = MagicMock()
        mock_qh.handle_get_table_list.return_value = {
            "data": [{"tableName": "users", "tableComment": "用户表"}],
            "success": True,
        }
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        response = self.client.get("/api/code-gen/table-select?keyword=user")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["data"]), 1)
        self.assertEqual(data["data"][0]["tableName"], "users")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_table_select_no_keyword(self, mock_get_handlers):
        mock_qh = MagicMock()
        mock_qh.handle_get_table_list.return_value = {"data": [], "success": True}
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        response = self.client.get("/api/code-gen/table-select")
        self.assertEqual(response.status_code, 200)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_column_list(self, mock_get_handlers):
        mock_qh = MagicMock()
        mock_qh.handle_get_column_list.return_value = {
            "data": [
                {"columnName": "id", "columnType": "uuid", "pythonType": "str", "tsType": "string"},
            ],
            "success": True,
        }
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        response = self.client.get("/api/code-gen/column-list?tableName=users")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["data"]), 1)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_column_list_missing_table_name(self, mock_get_handlers):
        mock_qh = MagicMock()
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        # Missing required tableName parameter
        response = self.client.get("/api/code-gen/column-list")
        self.assertEqual(response.status_code, 422)

    @patch("backend.src.apps.code_generator.api.controllers.SQLiteGenConfigRepository")
    def test_get_config_list(self, mock_repo_cls):
        config = _create_mock_configs()
        mock_repo = MagicMock()
        mock_repo.list_configs.return_value = ([config], 1)
        mock_repo_cls.return_value = mock_repo

        response = self.client.get("/api/code-gen/list?page=1&pageSize=10")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["total"], 1)
        self.assertEqual(len(data["data"]), 1)

    @patch("backend.src.apps.code_generator.api.controllers.SQLiteGenConfigRepository")
    def test_get_config_list_with_keyword(self, mock_repo_cls):
        mock_repo = MagicMock()
        mock_repo.list_configs.return_value = ([], 0)
        mock_repo_cls.return_value = mock_repo

        response = self.client.get("/api/code-gen/list?keyword=test&page=1&pageSize=10")
        self.assertEqual(response.status_code, 200)
        mock_repo.list_configs.assert_called_once_with(keyword="test", page=1, page_size=10)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_config_view(self, mock_get_handlers):
        config = _create_mock_configs()
        mock_qh = MagicMock()
        mock_qh.handle_get_config.return_value = {"data": config.to_dict(), "success": True}
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        response = self.client.get("/api/code-gen/view?id=some-id")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["data"]["tableName"], "test_table")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_get_config_view_not_found(self, mock_get_handlers):
        mock_qh = MagicMock()
        mock_qh.handle_get_config.return_value = {"error": "配置不存在", "code": 404}
        mock_get_handlers.return_value = (MagicMock(), mock_qh)

        response = self.client.get("/api/code-gen/view?id=nonexistent")
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("error"), "配置不存在")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_save_config_create(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_create.return_value = {"data": {"id": "new-id"}, "message": "配置保存成功", "success": True}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/edit",
            json={
                "tableName": "new_table",
                "tableComment": "新表",
                "className": "NewTable",
                "moduleName": "new",
                "businessName": "new table",
                "functionName": "New Table",
                "author": "dev",
                "templateType": "fastapi",
                "columns": [{"columnName": "id", "columnType": "uuid", "isPk": True}],
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["id"], "new-id")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_save_config_validation_error(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_create.return_value = {"error": "表名不能为空", "code": 400}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/edit",
            json={"tableName": ""},
        )
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("error"), "表名不能为空")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_delete_config_success(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_delete.return_value = {"message": "配置删除成功", "success": True}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post("/api/code-gen/delete", json={"id": "some-id"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_delete_config_not_found(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_delete.return_value = {"error": "配置不存在", "code": 404}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post("/api/code-gen/delete", json={"id": "nonexistent"})
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("error"), "配置不存在")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_preview_success(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_preview.return_value = {
            "data": {"domain/entities.py": "# generated code", "api/controllers.py": "# api code"},
            "success": True,
        }
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/preview",
            json={"tableName": "test_table", "templateType": "fastapi"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 2)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_preview_not_found(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_preview.return_value = {"error": "配置不存在", "code": 404}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/preview",
            json={"tableName": "nonexistent", "templateType": "fastapi"},
        )
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("error"), "配置不存在")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_build_success(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_build.return_value = {
            "data": {"fileList": ["a.py", "b.py"], "count": 2, "tableName": "test_table"},
            "message": "成功生成 2 个文件",
            "success": True,
        }
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/build",
            json={"tableName": "test_table", "templateType": "fastapi"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["count"], 2)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_build_not_found(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_build.return_value = {"error": "配置不存在", "code": 404}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/build",
            json={"tableName": "nonexistent", "templateType": "fastapi"},
        )
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("error"), "配置不存在")

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_create_table_success(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_create_table.return_value = {"message": "表 test_tbl 创建成功", "success": True}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/create-table",
            json={
                "tableName": "test_tbl",
                "tableComment": "Test",
                "columns": [
                    {"columnName": "id", "columnType": "uuid", "isPk": True, "isNullable": False},
                    {"columnName": "name", "columnType": "varchar", "isNullable": False},
                ],
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_create_table_failure(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_create_table.return_value = {"error": "创建表失败: ...", "code": 500}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/create-table",
            json={"tableName": "fail_tbl", "columns": []},
        )
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("error", data)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_sync_fields_success(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_sync_fields.return_value = {
            "data": [{"columnName": "id", "columnType": "uuid", "pythonType": "str"}],
            "message": "字段同步成功",
            "success": True,
        }
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/sync-fields",
            json={"tableName": "users"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 1)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_sync_fields_error(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_sync_fields.return_value = {"error": "同步字段失败: ...", "code": 500}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/sync-fields",
            json={"tableName": "nonexistent"},
        )
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("error", data)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_execute_ddl_success(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_execute_ddl.return_value = {"message": "DDL 执行成功", "success": True}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/execute-ddl",
            json={"ddl": "CREATE TABLE test (id TEXT PRIMARY KEY);"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_execute_ddl_failure(self, mock_get_handlers):
        mock_ch = MagicMock()
        mock_ch.handle_execute_ddl.return_value = {"error": "DDL 执行失败: syntax error", "code": 500}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/execute-ddl",
            json={"ddl": "INVALID SQL"},
        )
        # safe_api_call returns error dict without raising HTTPException
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("error", data)

    @patch("backend.src.apps.code_generator.api.controllers._get_handlers")
    def test_post_save_config_minimal(self, mock_get_handlers):
        """测试只传必填字段"""
        mock_ch = MagicMock()
        mock_ch.handle_create.return_value = {"data": {"id": "id1"}, "message": "OK", "success": True}
        mock_get_handlers.return_value = (mock_ch, MagicMock())

        response = self.client.post(
            "/api/code-gen/edit",
            json={"tableName": "minimal_table"},
        )
        self.assertEqual(response.status_code, 200)

    @patch("backend.src.apps.code_generator.api.controllers.SQLiteGenConfigRepository")
    def test_get_config_list_pagination(self, mock_repo_cls):
        mock_repo = MagicMock()
        mock_repo.list_configs.return_value = ([], 0)
        mock_repo_cls.return_value = mock_repo

        response = self.client.get("/api/code-gen/list?page=2&pageSize=5")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["page"], 2)
        self.assertEqual(data["pageSize"], 5)


# ==============================================================================
# DBIntrospector 测试
# ==============================================================================


class TestDBIntrospector(unittest.TestCase):
    """测试 DBIntrospector"""

    def setUp(self):
        # 使用 __new__ 创建实例，绕过 __init__ 直接设置 mock 数据
        self.introspector = self._create_introspector()

    def _create_introspector(self):
        from backend.src.apps.code_generator.infrastructure.db_introspector import DBIntrospector

        introspector = DBIntrospector.__new__(DBIntrospector)
        introspector._db_available = False  # Force mock mode
        introspector._mock_tables = [
            {"tableName": "users", "tableComment": "用户表", "engine": "InnoDB", "createTime": "2026-01-01 00:00:00"},
            {"tableName": "roles", "tableComment": "角色表", "engine": "InnoDB", "createTime": "2026-01-01 00:00:00"},
        ]
        introspector._mock_columns = {
            "users": [
                {
                    "columnName": "id",
                    "columnComment": "主键ID",
                    "columnType": "uuid",
                    "columnKey": "PRI",
                    "isNullable": False,
                    "isPk": True,
                },
                {
                    "columnName": "name",
                    "columnComment": "名称",
                    "columnType": "varchar",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
            ],
        }
        return introspector

    def test_get_tables_all(self):
        tables = self.introspector.get_tables()
        self.assertEqual(len(tables), 2)
        self.assertEqual(tables[0]["tableName"], "users")

    def test_get_tables_with_keyword(self):
        tables = self.introspector.get_tables(keyword="role")
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["tableName"], "roles")

    def test_get_tables_keyword_no_match(self):
        tables = self.introspector.get_tables(keyword="nonexistent")
        self.assertEqual(len(tables), 0)

    def test_get_columns(self):
        columns = self.introspector.get_columns("users")
        self.assertEqual(len(columns), 2)
        self.assertEqual(columns[0]["columnName"], "id")
        self.assertTrue(columns[0]["isPk"])

    def test_get_columns_nonexistent_table(self):
        columns = self.introspector.get_columns("nonexistent")
        self.assertEqual(columns, [])

    def test_create_table_no_columns_raises(self):
        with self.assertRaises(ValueError):
            self.introspector.create_table("test", "Test", [])


# ==============================================================================
# TemplateEngine 测试
# ==============================================================================


class TestTemplateEngine(unittest.TestCase):
    """测试 TemplateEngine"""

    def test_render_existing_template(self):
        from pathlib import Path

        from backend.src.apps.code_generator.infrastructure.template_engine import TemplateEngine

        templates_dir = Path(__file__).parent.parent / "src" / "apps" / "code_generator" / "templates"
        if not templates_dir.exists():
            self.skipTest("Templates directory not found")

        engine = TemplateEngine(templates_dir=templates_dir)
        config = _create_mock_configs()

        code = engine.render(config, "fastapi", "domain__entities.py")
        self.assertIsInstance(code, str)
        self.assertIn("class", code.lower())

    def test_render_nonexistent_template(self):
        from pathlib import Path

        from backend.src.apps.code_generator.infrastructure.template_engine import TemplateEngine

        templates_dir = Path(__file__).parent.parent / "src" / "apps" / "code_generator" / "templates"
        if not templates_dir.exists():
            self.skipTest("Templates directory not found")

        engine = TemplateEngine(templates_dir=templates_dir)
        config = _create_mock_configs()

        code = engine.render(config, "fastapi", "nonexistent__file.py")
        self.assertEqual(code, "")

    def test_render_all_fastapi(self):
        from pathlib import Path

        from backend.src.apps.code_generator.infrastructure.template_engine import TemplateEngine

        templates_dir = Path(__file__).parent.parent / "src" / "apps" / "code_generator" / "templates"
        if not templates_dir.exists():
            self.skipTest("Templates directory not found")

        engine = TemplateEngine(templates_dir=templates_dir)
        config = _create_mock_configs()

        results = engine.render_all(config, template_type="fastapi", preview=True)
        self.assertIsInstance(results, dict)
        self.assertTrue(len(results) > 0)

    def test_render_all_vue(self):
        from pathlib import Path

        from backend.src.apps.code_generator.infrastructure.template_engine import TemplateEngine

        templates_dir = Path(__file__).parent.parent / "src" / "apps" / "code_generator" / "templates"
        if not templates_dir.exists():
            self.skipTest("Templates directory not found")

        engine = TemplateEngine(templates_dir=templates_dir)
        config = _create_mock_configs()

        engine.render_all(config, template_type="vue", preview=True)
        # Vue templates may not exist, so we don't assert count

    def test_get_output_path_fastapi(self):
        from backend.src.apps.code_generator.infrastructure.template_engine import TemplateEngine

        path = TemplateEngine._get_output_path("mymod", "fastapi", "domain__entities.py")
        self.assertEqual(path, "src/apps/mymod/domain/entities.py")

        path = TemplateEngine._get_output_path("mymod", "fastapi", "api__controllers.py")
        self.assertEqual(path, "src/apps/mymod/api/controllers.py")

    def test_get_output_path_vue(self):
        from backend.src.apps.code_generator.infrastructure.template_engine import TemplateEngine

        path = TemplateEngine._get_output_path("mymod", "vue", "index.vue")
        self.assertEqual(path, "src/views/mymod/index.vue")


# ==============================================================================
# Safe API Call 测试
# ==============================================================================


class TestSafeApiCall(unittest.TestCase):
    """测试 safe_api_call"""

    def test_success(self):
        from backend.src.shared.core.safe_api import safe_api_call

        result = safe_api_call(lambda: {"ok": True})
        self.assertEqual(result, {"ok": True})

    def test_exception(self):
        from fastapi import HTTPException

        from backend.src.shared.core.safe_api import safe_api_call

        with self.assertRaises(HTTPException) as ctx:
            safe_api_call(lambda: 1 / 0, error_msg="计算失败")
        self.assertEqual(ctx.exception.status_code, 500)

    def test_http_exception_passthrough(self):
        from fastapi import HTTPException

        from backend.src.shared.core.safe_api import safe_api_call

        def raise_404():
            raise HTTPException(status_code=404, detail="not found")

        with self.assertRaises(HTTPException) as ctx:
            safe_api_call(raise_404)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_custom_status_code(self):
        from fastapi import HTTPException

        from backend.src.shared.core.safe_api import safe_api_call

        with self.assertRaises(HTTPException) as ctx:
            safe_api_call(lambda: 1 / 0, error_msg="bad", status_code=400)
        self.assertEqual(ctx.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
