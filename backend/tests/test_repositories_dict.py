"""
Tests for DictRepository - Unit Tests Only
"""


class TestDictRepositoryHelpers:
    """Test helper functions in dict_repository.py"""

    def test_gen_id_format(self):
        """Test _gen_id generates correct format"""
        from backend.src.apps.market_data.infrastructure.dict_repository import _gen_id

        id1 = _gen_id()
        id2 = _gen_id()

        # Should be different each time
        assert id1 != id2
        # Should contain timestamp and uuid-like part
        parts = id1.split("-")
        assert len(parts) == 2
        assert parts[0].isdigit()
        assert len(parts[1]) == 9

    def test_row_to_dict(self):
        """Test _row_to_dict conversion with sqlite3.Row-like mock"""
        import sqlite3

        # Create an actual sqlite3.Row by using connection's row_factory
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("SELECT 1 as id, 'test' as name")
        row = cursor.fetchone()

        from backend.src.apps.market_data.infrastructure.dict_repository import _row_to_dict

        result = _row_to_dict(row)
        assert result["id"] == 1
        assert result["name"] == "test"
        conn.close()


class TestDictRepositoryMocked:
    """Test DictRepository with mocked database operations"""

    def test_dict_repository_init(self):
        """Test DictRepository can be instantiated"""
        from backend.src.apps.market_data.infrastructure.dict_repository import DictRepository

        repo = DictRepository()
        assert repo is not None

    def test_get_dict_repository_singleton(self):
        """Test get_dict_repository returns singleton"""
        # Reset singleton
        import backend.src.apps.market_data.infrastructure.dict_repository as module
        from backend.src.apps.market_data.infrastructure.dict_repository import get_dict_repository

        module._dict_repository = None

        repo1 = get_dict_repository()
        repo2 = get_dict_repository()

        assert repo1 is repo2
        assert isinstance(repo1, module.DictRepository)


class TestDictRepositoryPresetData:
    """Test preset data constants"""

    def test_preset_types_exist(self):
        """Test _PRESET_TYPES contains expected types"""
        from backend.src.apps.market_data.infrastructure.dict_repository import _PRESET_TYPES

        assert len(_PRESET_TYPES) > 0
        # Should contain common types like status, sex, etc.
        type_codes = [t[0] for t in _PRESET_TYPES]
        assert "status" in type_codes
        assert "sex" in type_codes

    def test_preset_items_exist(self):
        """Test _PRESET_ITEMS contains expected items"""
        from backend.src.apps.market_data.infrastructure.dict_repository import _PRESET_ITEMS

        assert len(_PRESET_ITEMS) > 0
        # Each item should have type_code, label, value, sort, color
        for item in _PRESET_ITEMS:
            assert len(item) == 5
            type_code, label, value, sort, color = item
            assert isinstance(type_code, str)
            assert isinstance(label, str)
