"""测试夹具 - 应用公共依赖

注：把本目录测试标记为 slow 的钩子已上移到 ``backend/src/apps/crawler/conftest.py``，
因为 crawler 的测试分散在 ``tests/``、``cattle_global/tests/``、
``cattle_global/shipping/tests/`` 三处，只在 ``tests/`` 标会漏掉另外两处。
"""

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
