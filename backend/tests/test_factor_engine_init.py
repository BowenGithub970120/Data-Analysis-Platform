"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.__init__ — 因子引擎模块根
"""

from __future__ import annotations

import pytest


class TestFactorEngineImports:
    def test_import_factor_analyzer(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.analysis import FactorAnalyzer

        assert FactorAnalyzer is not None

    def test_import_preprocess_pipeline(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess import PreprocessPipeline

        assert PreprocessPipeline is not None

    def test_import_quick_preprocess(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess import quick_preprocess

        assert callable(quick_preprocess)

    def test_import_factor_generator(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorGenerator

        assert FactorGenerator is not None

    def test_import_factor_base(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase

        assert FactorBase is not None

    def test_import_formula_engine(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.generate import FormulaEngine

        assert FormulaEngine is not None

    def test_import_ast_sandbox_error(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.generate import ASTSandboxError

        assert issubclass(ASTSandboxError, ValueError)

    def test_import_full_registry(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import FULL_REGISTRY

        assert isinstance(FULL_REGISTRY, dict)
        assert len(FULL_REGISTRY) > 50

    def test_import_get_operator(self):
        from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import get_operator

        assert callable(get_operator)

    def test_top_level_reexports(self):
        from backend.src.apps.strategies.infrastructure.factor_engine import (
            FULL_REGISTRY,
            FactorAnalyzer,
            FactorBase,
            FactorGenerator,
            FormulaEngine,
            PreprocessPipeline,
            get_operator,
            quick_preprocess,
        )

        assert FactorAnalyzer is not None
        assert FactorBase is not None
        assert FactorGenerator is not None
        assert FormulaEngine is not None
        assert PreprocessPipeline is not None
        assert len(FULL_REGISTRY) > 50
        assert callable(get_operator)
        assert callable(quick_preprocess)


class TestGetattrLazyLoading:
    def test_factor_definition_lazy_load(self):
        from backend.src.apps.strategies.infrastructure import factor_engine

        obj = factor_engine.FactorDefinition
        assert obj is not None

    def test_factor_analysis_result_lazy_load(self):
        from backend.src.apps.strategies.infrastructure import factor_engine

        obj = factor_engine.FactorAnalysisResult
        assert obj is not None

    def test_unknown_attr_raises(self):
        from backend.src.apps.strategies.infrastructure import factor_engine

        with pytest.raises(AttributeError, match="no attribute"):
            _ = factor_engine.NonExistentAttr


class TestAllExports:
    def test_all_contains_expected_names(self):
        from backend.src.apps.strategies.infrastructure.factor_engine import __all__

        expected = {
            "FactorAnalyzer",
            "quick_preprocess",
            "PreprocessPipeline",
            "FactorGenerator",
            "FactorBase",
            "FormulaEngine",
            "ASTSandboxError",
            "FactorDefinition",
            "FactorAnalysisResult",
            "FULL_REGISTRY",
            "get_operator",
        }
        assert set(__all__) == expected
