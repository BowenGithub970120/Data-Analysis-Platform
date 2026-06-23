"""
Tests for ProfitRepository - Unit Tests Only
"""


class TestProfitRepositoryHelpers:
    """Test helper functions in profit_repository.py"""

    def test_row_to_record(self):
        """Test _row_to_record conversion"""

        class MockRow:
            def __init__(self):
                self._data = {
                    "id": 1,
                    "user_id": "user1",
                    "user_email": "user@example.com",
                    "user_name": "Test User",
                    "business_data": '{"revenue": 10000}',
                    "create_time": "2024-01-01T00:00:00",
                    "update_time": "2024-01-01T00:00:00",
                }

            def __getitem__(self, key):
                return self._data.get(key)

        from backend.repositories.profit_repository import _row_to_record

        result = _row_to_record(MockRow())

        assert result["id"] == 1
        assert result["userId"] == "user1"
        assert result["businessData"] == {"revenue": 10000}

    def test_row_to_record_null_user_name(self):
        """Test _row_to_record with null user_name"""

        class MockRow:
            def __init__(self):
                self._data = {
                    "id": 1,
                    "user_id": "user1",
                    "user_email": "user@example.com",
                    "user_name": None,
                    "business_data": "{}",
                    "create_time": "2024-01-01",
                    "update_time": "2024-01-01",
                }

            def __getitem__(self, key):
                return self._data.get(key)

        from backend.repositories.profit_repository import _row_to_record

        result = _row_to_record(MockRow())
        assert result["userName"] == "未知用户"

    def test_row_to_record_empty_business_data(self):
        """Test _row_to_record with empty business_data"""

        class MockRow:
            def __init__(self):
                self._data = {
                    "id": 1,
                    "user_id": "user1",
                    "user_email": "user@example.com",
                    "user_name": "User",
                    "business_data": None,
                    "create_time": "2024-01-01",
                    "update_time": "2024-01-01",
                }

            def __getitem__(self, key):
                return self._data.get(key)

        from backend.repositories.profit_repository import _row_to_record

        result = _row_to_record(MockRow())
        assert result["businessData"] == {}

    def test_row_to_draft(self):
        """Test _row_to_draft conversion"""

        class MockRow:
            def __init__(self):
                self._data = {
                    "id": 1,
                    "user_id": "user1",
                    "user_email": "user@example.com",
                    "draft_data": '{"form": "data"}',
                    "current_step": 3,
                    "create_time": "2024-01-01T00:00:00",
                    "update_time": "2024-01-02T00:00:00",
                }

            def __getitem__(self, key):
                return self._data.get(key)

        from backend.repositories.profit_repository import _row_to_draft

        result = _row_to_draft(MockRow())

        assert result["id"] == 1
        assert result["formData"] == {"form": "data"}
        assert result["draftData"] == {"form": "data"}
        assert result["currentStep"] == 3


class TestProfitRepositoryMocked:
    """Test ProfitRepository instantiation"""

    def test_profit_repository_init(self):
        """Test ProfitRepository can be instantiated"""
        from backend.repositories.profit_repository import ProfitRepository

        repo = ProfitRepository()
        assert repo is not None
