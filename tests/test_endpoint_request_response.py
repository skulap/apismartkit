from http import HTTPMethod
from unittest.mock import Mock

import pytest
from apismartkit.endpoint import Endpoint, ResponseType
from apismartkit.request import Request, RequestBuilder
from apismartkit.response import PaginatedResponse, Response


class TestEndpoint:
    """Тесты Endpoint"""

    def test_endpoint_initialization(self):
        """Тест инициализации endpoint"""
        endpoint = Endpoint(
            method=HTTPMethod.POST, path="/users/{user_id}", response_type=ResponseType.SINGLE_OBJECT, timeout=30.0
        )

        assert endpoint.method == HTTPMethod.POST
        assert endpoint.path == "/users/{user_id}"
        assert endpoint.response_type == ResponseType.SINGLE_OBJECT
        assert endpoint.timeout == 30.0

    def test_format_path(self):
        """Тест форматирования пути"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/users/{user_id}/posts/{post_id}")

        formatted = endpoint.format_path(user_id=123, post_id=456)

        assert formatted == "/users/123/posts/456"

    def test_format_path_missing_vars(self):
        """Тест форматирования пути с отсутствующими переменными"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/users/{user_id}")

        with pytest.raises(ValueError):
            endpoint.format_path()  # Не переданы user_id


class TestRequest:
    """Тесты Request"""

    def test_request_initialization(self):
        """Тест инициализации запроса"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(
            endpoint=endpoint, path_vars={"id": 1}, params={"active": True}, headers={"X-API-Key": "123"}, timeout=10.0
        )

        assert request.endpoint == endpoint
        assert request.path_vars == {"id": 1}
        assert request.params == {"active": True}
        assert request.headers == {"X-API-Key": "123"}
        assert request.timeout == 10.0

    def test_build_request_basic(self):
        """Тест сборки базового запроса"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test/{id}")
        request = Request(endpoint=endpoint, path_vars={"id": 123})

        method, path, params, data, headers = request.build_request()

        assert method == "GET"
        assert path == "/test/123"
        assert params == {}
        assert data is None
        assert "Content-Type" in headers

    def test_build_request_with_data(self):
        """Тест сборки запроса с данными"""
        endpoint = Endpoint(method=HTTPMethod.POST, path="/users")
        request_data = {"name": "John", "email": "john@example.com"}
        request = Request(endpoint=endpoint, data=request_data)

        method, path, params, data, headers = request.build_request()

        assert method == "POST"
        assert data is not None
        # Данные должны быть сериализованы в JSON
        assert "name" in data
        assert "john@example.com" in data

    def test_with_pagination(self):
        """Тест создания запроса с пагинацией"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/items", response_type=ResponseType.PAGINATED_LIST)
        request = Request(endpoint=endpoint)

        paginated_request = request.with_pagination(strategy="page", page_size=25)

        assert paginated_request.paginator is not None
        assert paginated_request.paginator.strategy.page_size == 25


class TestRequestBuilder:
    """Тесты RequestBuilder"""

    def test_fluid_interface(self):
        """Тест fluid interface builder"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test/{id}")

        request = (
            RequestBuilder(endpoint)
            .with_path_vars(id=123)
            .with_params({"active": True})
            .with_headers({"X-API-Key": "secret"})
            .with_timeout(15.0)
            .build()
        )

        assert request.path_vars == {"id": 123}
        assert request.params == {"active": True}
        assert request.headers == {"X-API-Key": "secret"}
        assert request.timeout == 15.0


class TestResponse:
    """Тесты Response"""

    def test_response_initialization(self):
        """Тест инициализации ответа"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint)
        mock_raw = Mock()
        mock_raw.status_code = 200

        response = Response(mock_raw, request)

        assert response.raw == mock_raw
        assert response.request == request
        assert response.status_code == 200
        assert response.success is True

    def test_as_object(self):
        """Тест получения ответа как объекта"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/users/{id}", response_type=ResponseType.SINGLE_OBJECT)
        request = Request(endpoint=endpoint)

        mock_raw = Mock()
        mock_raw.status_code = 200
        mock_raw.json.return_value = {"id": 1, "name": "John"}

        response = Response(mock_raw, request)
        result = response.as_object()

        assert result == {"id": 1, "name": "John"}

    def test_as_paginated(self):
        """Тест получения ответа как пагинированного"""
        endpoint = Endpoint(
            method=HTTPMethod.GET,
            path="/items",
            response_type=ResponseType.PAGINATED_LIST,
            pagination_keys={"items": "items", "meta": "meta"},
        )
        request = Request(endpoint=endpoint)

        mock_raw = Mock()
        mock_raw.status_code = 200
        mock_raw.json.return_value = {"items": [{"id": 1}, {"id": 2}], "meta": {"page": 1, "total": 10}}

        response = Response(mock_raw, request)
        result = response.as_paginated()

        assert isinstance(result, PaginatedResponse)
        assert len(result.items) == 2
        assert result.meta.page == 1

    def test_raise_for_status(self):
        """Тест проверки статуса"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/test")
        request = Request(endpoint=endpoint)

        mock_raw = Mock()
        mock_raw.status_code = 404
        mock_raw.raise_for_status.side_effect = Exception("Not Found")

        response = Response(mock_raw, request)

        with pytest.raises(Exception):
            response.raise_for_status()
