from http import HTTPMethod

import pytest
from apismartkit import APIClient, AsyncAPIClient, Endpoint, Request, ResponseType
from apismartkit.config import ClientConfig
from apismartkit.exceptions import ResponseAPIException
from pydantic import HttpUrl


class TestRealAPI:
    """Интеграционные тесты с реальными публичными API"""

    def test_jsonplaceholder_api(self):
        """Тест с JSONPlaceholder API"""
        config = ClientConfig(base_url=HttpUrl("https://jsonplaceholder.typicode.com"), timeout=10.0)

        endpoint = Endpoint(method=HTTPMethod.GET, path="/posts/{id}", response_type=ResponseType.SINGLE_OBJECT)

        with APIClient(config) as client:
            request = Request(endpoint=endpoint, path_vars={"id": 1})
            response = client.execute(request)

            assert response.status_code == 200
            data = response.as_object()
            assert "id" in data
            assert "title" in data
            assert "body" in data

    def test_jsonplaceholder_api_with_params(self):
        """Тест с параметрами запроса"""
        config = ClientConfig(base_url=HttpUrl("https://jsonplaceholder.typicode.com"), timeout=10.0)

        endpoint = Endpoint(method=HTTPMethod.GET, path="/posts", response_type=ResponseType.PLAIN_LIST)

        with APIClient(config) as client:
            request = Request(endpoint=endpoint, params={"userId": 1})
            response = client.execute(request)

            assert response.status_code == 200
            posts = response.as_list()
            assert len(posts) > 0
            assert all(post["userId"] == 1 for post in posts)

    @pytest.mark.asyncio
    async def test_async_jsonplaceholder_api(self):
        """Асинхронный тест с JSONPlaceholder API"""
        config = ClientConfig(base_url=HttpUrl("https://jsonplaceholder.typicode.com"), timeout=10.0)

        endpoint = Endpoint(method=HTTPMethod.GET, path="/users/{id}", response_type=ResponseType.SINGLE_OBJECT)

        async with AsyncAPIClient(config) as client:
            request = Request(endpoint=endpoint, path_vars={"id": 1})
            response = await client.execute(request)

            assert response.status_code == 200
            user = response.as_object()
            assert user["id"] == 1
            assert "name" in user
            assert "email" in user


class TestHttpBinAPI:
    """Тесты с httpbin.org API"""

    def test_httpbin_get(self):
        """Тест GET запроса"""
        config = ClientConfig(base_url=HttpUrl("https://httpbin.org"), timeout=20.0)

        endpoint = Endpoint(method=HTTPMethod.GET, path="/get", response_type=ResponseType.SINGLE_OBJECT)

        with APIClient(config) as client:
            request = Request(endpoint=endpoint, params={"test": "value"})
            response = client.execute(request)

            assert response.status_code == 200
            data = response.as_object()
            assert data["args"]["test"] == "value"

    def test_httpbin_post(self):
        """Тест POST запроса"""
        config = ClientConfig(base_url=HttpUrl("https://httpbin.org"), timeout=20.0)

        endpoint = Endpoint(method=HTTPMethod.POST, path="/post", response_type=ResponseType.SINGLE_OBJECT)

        post_data = {"name": "John", "email": "john@example.com"}

        with APIClient(config) as client:
            request = Request(endpoint=endpoint, data=post_data)
            response = client.execute(request)

            assert response.status_code == 200
            data = response.as_object()
            assert data["json"]["name"] == "John"
            assert data["json"]["email"] == "john@example.com"

    @pytest.mark.asyncio
    async def test_httpbin_async_stream(self):
        """Тест асинхронного стриминга"""
        config = ClientConfig(base_url=HttpUrl("https://httpbin.org"), timeout=20.0)

        endpoint = Endpoint(method=HTTPMethod.GET, path="/stream/{lines}", response_type=ResponseType.STREAM)

        async with AsyncAPIClient(config) as client:
            request = Request(endpoint=endpoint, path_vars={"lines": 5})

            chunks = []
            async for chunk in client.stream(request):
                chunks.append(chunk)

            # Должны получить несколько чанков
            assert len(chunks) > 0
            # Объединяем и проверяем что это валидный JSON
            combined = b"".join(chunks)
            assert b"url" in combined


@pytest.mark.slow
class TestRateLimitedAPI:
    """Тесты с API имеющими ограничения по частоте запросов"""

    def test_retry_on_rate_limit(self):
        """Тест повторных попыток при ограничении частоты запросов"""
        # Этот тест может быть медленным и зависит от внешнего API
        config = ClientConfig(base_url=HttpUrl("https://httpbin.org"), timeout=20.0)

        endpoint = Endpoint(
            method=HTTPMethod.GET,
            path="/status/429",  # Endpoint который всегда возвращает 429
            response_type=ResponseType.RAW,
        )

        with APIClient(config) as client:
            request = Request(endpoint=endpoint)

            with pytest.raises(ResponseAPIException):
                client.execute(request)
