"""Business Domain Entity Tests"""

from backend.src.apps.business.domain.entities import (
    BusinessRecord,
    Draft,
)


class TestBusinessRecord:
    """BusinessRecord 聚合根测试"""

    def test_create_business_record(self):
        """测试创建业务记录"""
        record = BusinessRecord(
            user_id="user123",
            user_email="test@example.com",
            user_name="Test User",
            business_data={"product": "牛肉", "quantity": 100},
        )

        assert record.user_id == "user123"
        assert record.user_email == "test@example.com"
        assert record.user_name == "Test User"
        assert record.business_data == {"product": "牛肉", "quantity": 100}
        assert record.id is None

    def test_update_data(self):
        """测试更新业务数据"""
        record = BusinessRecord(
            user_id="user123",
            business_data={"product": "牛肉"},
        )

        original_time = record.update_time
        record.update_data({"product": "猪肉", "quantity": 200})

        assert record.business_data == {"product": "猪肉", "quantity": 200}
        assert record.update_time >= original_time

    def test_to_dict(self):
        """测试转换为字典"""
        record = BusinessRecord(
            id=1,
            user_id="user123",
            user_email="test@example.com",
            user_name="Test User",
            business_data={"product": "牛肉"},
        )

        result = record.to_dict()

        assert result["id"] == 1
        assert result["userId"] == "user123"
        assert result["userEmail"] == "test@example.com"
        assert result["userName"] == "Test User"
        assert result["businessData"] == {"product": "牛肉"}


class TestDraft:
    """Draft 值对象测试"""

    def test_create_draft(self):
        """测试创建草稿"""
        draft = Draft(
            user_id="user123",
            email="test@example.com",
            draft_data={"step": 1, "data": {}},
            current_step=1,
        )

        assert draft.user_id == "user123"
        assert draft.email == "test@example.com"
        assert draft.current_step == 1

    def test_update_draft(self):
        """测试更新草稿"""
        draft = Draft(
            user_id="user123",
            email="test@example.com",
            draft_data={"step": 1},
            current_step=1,
        )

        original_time = draft.update_time
        draft.update({"step": 2, "data": {"name": "test"}}, step=2)

        assert draft.draft_data == {"step": 2, "data": {"name": "test"}}
        assert draft.current_step == 2
        assert draft.update_time >= original_time

    def test_to_dict(self):
        """测试转换为字典"""
        draft = Draft(
            user_id="user123",
            email="test@example.com",
            draft_data={"step": 1},
            current_step=1,
        )

        result = draft.to_dict()

        assert result["userId"] == "user123"
        assert result["email"] == "test@example.com"
        assert result["currentStep"] == 1
