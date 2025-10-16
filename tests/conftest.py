import asyncio
import logging
from http import HTTPMethod
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from apismartkit import (
    Endpoint,
    ResponseType,
)
from apismartkit.config import ClientConfig
from pydantic import HttpUrl


@pytest.fixture
def sample_config():
    """Базовая конфигурация для тестов"""
    return ClientConfig(base_url=HttpUrl("https://api.example.com"), timeout=5.0, max_retries=2)


@pytest.fixture
def mock_endpoint():
    """Mock endpoint для тестов"""
    return Endpoint(method=HTTPMethod.GET, path="/test", response_type=ResponseType.SINGLE_OBJECT)


@pytest.fixture
def mock_endpoint_with_path_vars():
    """Mock endpoint с path variables"""
    return Endpoint(method=HTTPMethod.GET, path="/test/{id}", response_type=ResponseType.SINGLE_OBJECT)


@pytest.fixture
def mock_paginated_endpoint():
    """Paginated endpoint для тестов"""
    return Endpoint(
        method=HTTPMethod.GET,
        path="/items",
        response_type=ResponseType.PAGINATED_LIST,
        pagination_keys={"items": "items", "meta": "meta"},
    )


@pytest.fixture
def mock_response():
    """Mock HTTP response для синхронного клиента"""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 200
    response.headers = {"Content-Type": "application/json"}
    response.json.return_value = {"id": 1, "name": "test"}
    response.content = b'{"id": 1, "name": "test"}'
    response.is_success = True
    response.is_error = False
    response.raise_for_status.return_value = None
    return response


@pytest.fixture
def mock_async_response():
    """Mock async HTTP response для асинхронного клиента"""
    # Создаем MagicMock с правильной спецификацией
    response = MagicMock(spec=httpx.Response)
    response.status_code = 200
    response.headers = {"Content-Type": "application/json"}
    response.json.return_value = {"id": 1, "name": "test"}
    response.content = b'{"id": 1, "name": "test"}'
    response.is_success = True
    response.is_error = False
    response.raise_for_status.return_value = None

    # Для асинхронных методов используем AsyncMock
    response.aread = AsyncMock(return_value=b'{"id": 1, "name": "test"}')
    response.aiter_bytes = AsyncMock()
    response.aiter_bytes.__aiter__.return_value = [b"chunk1", b"chunk2"]

    return response


@pytest.fixture
def async_client_mock():
    """Mock для асинхронного клиента httpx.AsyncClient"""
    client = AsyncMock(spec=httpx.AsyncClient)

    # Настраиваем методы для возврата корректных моков
    client.request = AsyncMock()
    client.stream = AsyncMock()

    return client


@pytest.fixture
def event_loop():
    """Фикстура для asyncio event loop"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Настройка логирования для тестов
logging.basicConfig(level=logging.DEBUG)
