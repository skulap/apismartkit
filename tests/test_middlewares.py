import time
from http import HTTPMethod
from unittest.mock import Mock

import pytest
from apismartkit.config import CircuitBreakerConfig
from apismartkit.endpoint import Endpoint
from apismartkit.exceptions import APIClientException, CircuitBreakerOpen
from apismartkit.middlewares import (
    CacheMiddleware,
    CircuitBreakerMiddleware,
    LoggingMiddleware,
    MetricsMiddleware,
    RetryMiddleware,
)
from apismartkit.request import Request
from apismartkit.response import Response


class TestLoggingMiddleware:
    """Тесты LoggingMiddleware"""

    def test_sanitize_headers(self):
        """Тест фильтрации чувствительных заголовков"""
        middleware = LoggingMiddleware(sensitive_headers=["Authorization", "X-API-Key"])

        headers = {"Authorization": "Bearer secret", "Content-Type": "application/json", "X-API-Key": "12345"}

        sanitized = middleware._sanitize_headers(headers)

        assert sanitized["Authorization"] == "***"
        assert sanitized["X-API-Key"] == "***"
        assert sanitized["Content-Type"] == "application/json"

    def test_sanitize_params(self):
        """Тест фильтрации чувствительных параметров"""
        middleware = LoggingMiddleware()

        params = {"password": "secret123", "token": "abc123", "page": 1}

        sanitized = middleware._sanitize_params(params)

        assert sanitized["password"] == "***"
        assert sanitized["token"] == "***"
        assert sanitized["page"] == 1

    @pytest.mark.asyncio
    async def test_on_request_async(self):
        """Тест асинхронного обработчика запроса"""
        middleware = LoggingMiddleware()
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint)

        # Не должно быть исключений
        result = await middleware.on_request_async(request)
        assert result == request

    def test_on_request_sync(self):
        """Тест синхронного обработчика запроса"""
        middleware = LoggingMiddleware()
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint)

        result = middleware.on_request_sync(request)
        assert result == request


class TestRetryMiddleware:
    """Тесты RetryMiddleware"""

    def test_should_retry(self):
        """Тест условия повторной попытки"""
        middleware = RetryMiddleware()

        # Должно повторять для 500 ошибок
        error = APIClientException("Error", status_code=500)
        assert middleware.should_retry(error) is True

        # Не должно повторять для 400 ошибок
        error = APIClientException("Error", status_code=400)
        assert middleware.should_retry(error) is False

    def test_retry_delay_calculation(self):
        """Тест расчета задержки"""
        middleware = RetryMiddleware()

        # Экспоненциальная backoff
        assert middleware.get_retry_delay(1) == 0.1  # 0.1 * 2^0
        assert middleware.get_retry_delay(2) == 0.2  # 0.1 * 2^1
        assert middleware.get_retry_delay(3) == 0.4  # 0.1 * 2^2


class TestCacheMiddleware:
    """Тесты CacheMiddleware"""

    def test_cache_operations(self):
        """Тест операций кэширования"""
        middleware = CacheMiddleware(default_ttl=60)

        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint, params={"id": 1})

        # Помещаем в кэш
        cache_key = middleware._get_cache_key(request)
        middleware._cache[cache_key] = (b"cached_data", time.time() + 60)

        # Проверяем что ключ генерируется корректно
        assert cache_key == "GET:/test:{'id': 1}"

    @pytest.mark.asyncio
    async def test_cache_clear(self):
        """Тест очистки кэша"""
        middleware = CacheMiddleware()
        middleware._cache["test_key"] = (b"data", time.time() + 60)

        middleware.clear_cache()

        assert len(middleware._cache) == 0


class TestMetricsMiddleware:
    """Тесты MetricsMiddleware"""

    @pytest.mark.asyncio
    async def test_metrics_collection(self):
        """Тест сбора метрик"""
        middleware = MetricsMiddleware()

        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint)

        # Обрабатываем запрос
        await middleware.on_request_async(request)

        # Создаем mock response
        mock_response = Mock()
        mock_response.status_code = 200
        response = Response(mock_response, request)

        # Обрабатываем ответ
        await middleware.on_response_async(response)

        metrics = middleware.get_metrics()

        assert metrics["total_requests"] == 1
        assert metrics["successful_requests"] == 1
        assert metrics["requests_by_status"][200] == 1
        assert metrics["average_duration"] > 0


class TestCircuitBreakerMiddleware:
    """Тесты CircuitBreakerMiddleware"""

    @pytest.mark.asyncio
    async def test_circuit_breaker_flow(self):
        """Тест работы circuit breaker"""
        middleware = CircuitBreakerMiddleware(config=CircuitBreakerConfig(failure_threshold=2, recovery_timeout=1.0))

        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint)

        # Первый запрос - circuit закрыт
        result = await middleware.on_request_async(request)
        assert result == request
        assert middleware.state.value == "closed"

        # Имитируем несколько ошибок
        for _ in range(2):
            error = APIClientException("Server error", status_code=500)
            await middleware.on_error_async(error)

        # Circuit должен открыться
        assert middleware.state.value == "open"

        # Следующий запрос должен вызвать исключение
        with pytest.raises(CircuitBreakerOpen):
            await middleware.on_request_async(request)
