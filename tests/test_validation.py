from http import HTTPMethod
from typing import Optional

import pytest
from apismartkit.endpoint import Endpoint
from apismartkit.exceptions import (
    APIClientException,
    ParamsValidationError,
    RequestValidationError,
)
from apismartkit.request import Request
from pydantic import BaseModel, Field


class UserCreateSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
    age: Optional[int] = Field(None, ge=0, le=150)


class UserQuerySchema(BaseModel):
    active: bool
    role: Optional[str] = None


class TestValidation:
    """Тесты валидации"""

    def test_request_validation_success(self):
        """Тест успешной валидации запроса"""
        endpoint = Endpoint(method=HTTPMethod.POST, path="/users", request_schema=UserCreateSchema)

        valid_data = {"name": "John Doe", "email": "john@example.com", "age": 30}

        request = Request(endpoint=endpoint, data=valid_data)

        # Не должно быть исключений
        request.validate()
        assert request._validated is True

    def test_request_validation_failure(self):
        """Тест неудачной валидации запроса"""
        endpoint = Endpoint(method=HTTPMethod.POST, path="/users", request_schema=UserCreateSchema)

        invalid_data = {
            "name": "",  # Слишком короткое имя
            "email": "invalid-email",  # Невалидный email
            "age": 200,  # Слишком большой возраст
        }

        request = Request(endpoint=endpoint, data=invalid_data)

        with pytest.raises(RequestValidationError):
            request.validate()

    def test_params_validation_success(self):
        """Тест успешной валидации параметров"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/users", params_schema=UserQuerySchema)

        valid_params = {"active": True, "role": "admin"}

        request = Request(endpoint=endpoint, params=valid_params)
        request.validate()

        assert request._validated_params is not None

    def test_params_validation_failure(self):
        """Тест неудачной валидации параметров"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/users", params_schema=UserQuerySchema)

        # UserQuerySchema не имеет поля 'invalid_field'
        invalid_params = {"invalid_field": "value"}

        request = Request(endpoint=endpoint, params=invalid_params)

        with pytest.raises(ParamsValidationError):
            request.validate()


class TestExceptions:
    """Тесты исключений"""

    def test_api_client_exception(self):
        """Тест базового исключения"""
        exception = APIClientException(message="Test error", status_code=400, code="test_error")

        assert exception.message == "Test error"
        assert exception.status_code == 400
        assert exception.error.code == "test_error"
        assert exception.request_id is not None

    def test_exception_to_dict(self):
        """Тест преобразования исключения в словарь"""
        exception = APIClientException("Test error")
        result = exception.to_dict()

        assert "message" in result
        assert "request_id" in result
        assert "timestamp" in result
        assert "error" in result

    def test_request_validation_error(self):
        """Тест исключения валидации запроса"""
        exception = RequestValidationError(message="Invalid data", field="email")

        assert "Request validation failed" in exception.message
        assert exception.error.details["field"] == "email"
