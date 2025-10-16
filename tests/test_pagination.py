from http import HTTPMethod

import pytest
from apismartkit.endpoint import Endpoint, ResponseType
from apismartkit.pagination import LimitOffsetPagination, PagePagination, Paginator
from apismartkit.request import Request


class TestPagePagination:
    """Тесты пагинации по страницам"""

    def test_page_pagination_initialization(self):
        """Тест инициализации"""
        pagination = PagePagination(page_size=20, page_param="page")

        assert pagination.page_size == 20
        assert pagination.page_param == "page"
        assert pagination.current_page == 1

    def test_get_params(self):
        """Тест получения параметров"""
        pagination = PagePagination(page_size=25)
        params = pagination.get_params()

        assert params == {"page": 1, "page_size": 25}

    def test_update_from_response(self):
        """Тест обновления из ответа"""
        pagination = PagePagination()
        response_meta = {"total": 100, "pages": 10}

        pagination.update_from_response(response_meta)

        assert pagination.total_items == 100
        assert pagination.total_pages == 10

    def test_has_next_page(self):
        """Тест проверки наличия следующей страницы"""
        pagination = PagePagination()

        # Без информации о total_pages - всегда есть следующая
        assert pagination.has_next_page() is True

        # С информацией о total_pages
        pagination.total_pages = 5
        pagination.current_page = 3
        assert pagination.has_next_page() is True

        pagination.current_page = 5
        assert pagination.has_next_page() is False

    def test_next_page(self):
        """Тест перехода к следующей странице"""
        pagination = PagePagination()
        pagination.total_pages = 3

        pagination.next_page()
        assert pagination.current_page == 2

        pagination.next_page()
        assert pagination.current_page == 3

        # Должно вызвать StopIteration на последней странице
        with pytest.raises(StopIteration):
            pagination.next_page()


class TestLimitOffsetPagination:
    """Тесты пагинации по лимиту и смещению"""

    def test_limit_offset_initialization(self):
        """Тест инициализации"""
        pagination = LimitOffsetPagination(limit=50, offset_param="skip")

        assert pagination.limit == 50
        assert pagination.offset_param == "skip"
        assert pagination.current_offset == 0

    def test_get_params(self):
        """Тест получения параметров"""
        pagination = LimitOffsetPagination(limit=30, offset_param="offset")
        pagination.current_offset = 60

        params = pagination.get_params()

        assert params == {"limit": 30, "offset": 60}

    def test_has_next_page(self):
        """Тест проверки наличия следующей страницы"""
        pagination = LimitOffsetPagination(limit=10)

        # Без информации о total_items - всегда есть следующая
        assert pagination.has_next_page() is True

        # С информацией о total_items
        pagination.total_items = 25
        pagination.current_offset = 10
        assert pagination.has_next_page() is True

        pagination.current_offset = 20
        assert pagination.has_next_page() is False

        pagination.current_offset = 25
        assert pagination.has_next_page() is False


class TestPaginator:
    """Тесты основного класса пагинации"""

    def test_paginator_initialization(self):
        """Тест инициализации пагинатора"""
        paginator = Paginator(strategy="page", page_size=25)

        assert isinstance(paginator.strategy, PagePagination)
        assert paginator.strategy.page_size == 25

    def test_bind_to_request(self):
        """Тест привязки к запросу"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/items", response_type=ResponseType.PAGINATED_LIST)
        request = Request(endpoint=endpoint)
        paginator = Paginator(strategy="page")

        paginator.bind_to_request(request)
        assert paginator._request == request

    def test_get_next_page(self):
        """Тест получения следующей страницы"""
        endpoint = Endpoint(method=HTTPMethod.GET, path="/items", response_type=ResponseType.PAGINATED_LIST)
        request = Request(endpoint=endpoint, params={"filter": "active"})
        paginator = Paginator(strategy="page", page_size=10)
        paginator.bind_to_request(request)

        # Устанавливаем состояние для тестирования
        paginator.strategy.total_pages = 3

        # Получаем первую следующую страницу
        next_request = paginator.get_next_page()
        assert next_request is not None
        assert next_request.params["page"] == 2
        assert next_request.params["filter"] == "active"

        # Переходим на последнюю страницу
        paginator.strategy.current_page = 3
        next_request = paginator.get_next_page()
        assert next_request is None
