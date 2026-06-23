"""测试夹具 - 应用公共依赖"""

from unittest.mock import MagicMock

import pytest


@pytest.fixture
def mock_session():
    """Mock SQLAlchemy session"""
    return MagicMock()


@pytest.fixture
def mock_db(mock_session):
    """Mock database dependency"""
    yield mock_session
