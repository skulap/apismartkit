from http import HTTPMethod
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from apismartkit import APIClient, AsyncAPIClient, Endpoint, Request
from apismartkit.exceptions import RequestValidationError


class TestAPIClient:
    """Тесты синхронного клиента"""

    def test_client_initialization(self, sample_config):
        """Тест инициализации клиента"""
        client = APIClient(sample_config)

        assert client.config == sample_config
        assert client._client is not None
        assert len(client._middlewares) >= 2  # Logging + Retry

    def test_context_manager(self, sample_config):
        """Тест работы контекстного менеджера"""
        with APIClient(sample_config) as client:
            assert client._client is not None
            # Проверяем что клиент создан
            assert client.client is not None

        # Проверяем что клиент закрыт после выхода из контекста
        assert client._client is None

    def test_build_request(self, sample_config, mock_endpoint):
        """Тест создания запроса через builder"""
        client = APIClient(sample_config)

        request = client.build_request(mock_endpoint).with_params({"active": True}).build()

        assert request.endpoint == mock_endpoint
        assert request.params == {"active": True}

    def test_execute_success(self, sample_config, mock_endpoint, mock_response):
        """Тест успешного выполнения запроса"""
        with patch.object(APIClient, "client") as mock_client:
            mock_client.request.return_value = mock_response

            client = APIClient(sample_config)
            request = Request(endpoint=mock_endpoint)
            response = client.execute(request)

            assert response.status_code == 200
            assert response.success is True
            mock_client.request.assert_called_once()

    def test_execute_with_validation_error(self, sample_config):
        """Тест выполнения с ошибкой валидации"""
        from pydantic import BaseModel

        class TestSchema(BaseModel):
            name: str
            age: int

        endpoint = Endpoint(method=HTTPMethod.POST, path="/test", request_schema=TestSchema)

        client = APIClient(sample_config)
        request = Request(endpoint=endpoint, data={"invalid": "data"})

        with pytest.raises(RequestValidationError):
            client.execute(request)

    def test_paginate(self, sample_config, mock_paginated_endpoint):
        """Тест пагинации"""
        # Mock responses для пагинации
        mock_responses = [
            MagicMock(spec=httpx.Response),
            MagicMock(spec=httpx.Response),
            MagicMock(spec=httpx.Response),
        ]

        for i, resp in enumerate(mock_responses):
            resp.status_code = 200
            resp.headers = {"Content-Type": "application/json"}
            resp.json.return_value = {
                "items": [{"id": i * 10 + j} for j in range(5)],
                "meta": {"page": i + 1, "total": 15, "pages": 3},
            }
            resp.is_success = True
            resp.is_error = False
            resp.raise_for_status.return_value = None

        with patch.object(APIClient, "client") as mock_client:
            mock_client.request.side_effect = mock_responses

            client = APIClient(sample_config)
            request = Request(endpoint=mock_paginated_endpoint)

            responses = list(client.paginate(request))

            assert len(responses) == 3
            assert mock_client.request.call_count == 3

    def test_retry_on_failure(self, sample_config, mock_endpoint):
        """Тест повторных попыток при ошибках"""
        mock_responses = [
            MagicMock(spec=httpx.Response),  # Первый запрос - 500 ошибка
            MagicMock(spec=httpx.Response),  # Второй запрос - успех
        ]

        # Настраиваем первый ответ (ошибка)
        mock_responses[0].status_code = 500
        mock_responses[0].headers = {"Content-Type": "application/json"}
        mock_responses[0].json.return_value = {"error": "Server error"}
        mock_responses[0].is_success = False
        mock_responses[0].is_error = True
        mock_responses[0].raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server error", request=MagicMock(), response=mock_responses[0]
        )

        # Настраиваем второй ответ (успех)
        mock_responses[1].status_code = 200
        mock_responses[1].headers = {"Content-Type": "application/json"}
        mock_responses[1].json.return_value = {"success": True}
        mock_responses[1].is_success = True
        mock_responses[1].is_error = False
        mock_responses[1].raise_for_status.return_value = None

        with patch.object(APIClient, "client") as mock_client:
            mock_client.request.side_effect = mock_responses

            client = APIClient(sample_config)
            request = Request(endpoint=mock_endpoint)

            # Этот вызов должен выполнить 2 запроса из-за повторной попытки
            response = client.execute(request)

            # Проверяем что запрос выполнился успешно
            assert response.status_code == 200
            # Проверяем что было 2 вызова (первый неудачный + повторный успешный)
            assert mock_client.request.call_count == 2


class TestAsyncAPIClient:
    """Тесты асинхронного клиента"""

    @pytest.mark.asyncio
    async def test_async_client_initialization(self, sample_config):
        """Тест инициализации асинхронного клиента"""
        async with AsyncAPIClient(sample_config) as client:
            assert client.config == sample_config
            assert client.client is not None
            assert hasattr(client.client, "request")

    @pytest.mark.asyncio
    async def test_async_execute_success(self, sample_config, mock_endpoint, mock_async_response):
        """Тест успешного асинхронного выполнения"""
        # Создаем мок для асинхронного клиента
        async_client_mock = AsyncMock(spec=httpx.AsyncClient)
        async_client_mock.request = AsyncMock(return_value=mock_async_response)

        with patch("apismartkit.client.httpx.AsyncClient", return_value=async_client_mock):
            async with AsyncAPIClient(sample_config) as client:
                request = Request(endpoint=mock_endpoint)
                response = await client.execute(request)

                assert response.status_code == 200
                assert response.success is True
                async_client_mock.request.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_execute_bulk(self, sample_config, mock_endpoint, mock_async_response):
        """Тест массового выполнения запросов"""
        # Создаем мок для асинхронного клиента
        async_client_mock = AsyncMock(spec=httpx.AsyncClient)
        async_client_mock.request = AsyncMock(return_value=mock_async_response)

        with patch("apismartkit.client.httpx.AsyncClient", return_value=async_client_mock):
            async with AsyncAPIClient(sample_config) as client:
                requests = [Request(endpoint=mock_endpoint) for _ in range(5)]

                responses = await client.execute_bulk(requests, max_concurrent=2)

                assert len(responses) == 5
                assert async_client_mock.request.call_count == 5

    @pytest.mark.asyncio
    async def test_async_paginate(self, sample_config, mock_paginated_endpoint):
        """Тест асинхронной пагинации"""
        # Создаем mock responses
        mock_responses = [MagicMock(spec=httpx.Response), MagicMock(spec=httpx.Response)]

        for i, resp in enumerate(mock_responses):
            resp.status_code = 200
            resp.headers = {"Content-Type": "application/json"}
            resp.json.return_value = {
                "items": [{"id": i * 5 + j} for j in range(5)],
                "meta": {"page": i + 1, "total": 10, "pages": 2},
            }
            resp.is_success = True
            resp.is_error = False
            resp.raise_for_status.return_value = None

        # Создаем мок для асинхронного клиента
        async_client_mock = AsyncMock(spec=httpx.AsyncClient)
        async_client_mock.request = AsyncMock(side_effect=mock_responses)

        with patch("apismartkit.client.httpx.AsyncClient", return_value=async_client_mock):
            async with AsyncAPIClient(sample_config) as client:
                request = Request(endpoint=mock_paginated_endpoint)

                responses = []
                async for response in client.paginate(request):
                    responses.append(response)

                assert len(responses) == 2
                assert async_client_mock.request.call_count == 2

    @pytest.mark.asyncio
    async def test_async_stream(self, sample_config, mock_endpoint_with_path_vars):
        """Тест потокового чтения"""
        # Создаем mock response для стриминга
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.is_success = True
        mock_response.is_error = False
        mock_response.raise_for_status.return_value = None

        # Настраиваем асинхронный итератор для чанков
        async def chunk_generator():
            for chunk in [b"chunk1", b"chunk2", b"chunk3"]:
                yield chunk

        mock_response.aiter_bytes.return_value = chunk_generator()

        # Создаем мок для асинхронного клиента и стрима
        async_client_mock = AsyncMock(spec=httpx.AsyncClient)

        # Настраиваем контекстный менеджер для stream
        stream_context = AsyncMock()
        stream_context.__aenter__ = AsyncMock(return_value=mock_response)
        stream_context.__aexit__ = AsyncMock(return_value=None)
        async_client_mock.stream.return_value = stream_context

        with patch("apismartkit.client.httpx.AsyncClient", return_value=async_client_mock):
            async with AsyncAPIClient(sample_config) as client:
                request = Request(endpoint=mock_endpoint_with_path_vars, path_vars={"id": 123})

                chunks = []
                async for chunk in client.stream(request):
                    chunks.append(chunk)

                assert chunks == [b"chunk1", b"chunk2", b"chunk3"]
