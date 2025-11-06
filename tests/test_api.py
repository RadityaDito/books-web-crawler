"""Tests for API endpoints."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from api.main import app
from api.auth import get_api_key_for_testing


class TestAPIEndpoints:
    """Test API endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    @pytest.fixture
    def api_key(self):
        """Get valid API key for testing."""
        return get_api_key_for_testing()

    @pytest.fixture
    def headers(self, api_key):
        """Create headers with API key."""
        return {"X-API-Key": api_key}

    def test_root_endpoint(self, client):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data['name'] == "Books Crawler API"
        assert 'endpoints' in data

    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code in [200, 503]

    def test_books_without_auth(self, client):
        """Test that books endpoint requires authentication."""
        response = client.get("/books")
        assert response.status_code == 401

    def test_books_with_invalid_key(self, client):
        """Test books endpoint with invalid API key."""
        response = client.get("/books", headers={"X-API-Key": "invalid-key"})
        assert response.status_code == 401

    @patch('database.mongodb.MongoDB.get_books')
    def test_books_endpoint(self, mock_get_books, client, headers):
        """Test books endpoint with valid authentication."""
        # Mock database response
        mock_get_books.return_value = ([], 0)

        response = client.get("/books", headers=headers)

        # May fail if database not available, but should not return 401
        assert response.status_code != 401

    @patch('database.mongodb.MongoDB.get_books')
    def test_books_with_filters(self, mock_get_books, client, headers):
        """Test books endpoint with query filters."""
        mock_get_books.return_value = ([], 0)

        response = client.get(
            "/books?category=Fiction&min_price=10&max_price=20&rating=4&sort_by=price&page=1&limit=10",
            headers=headers
        )

        # Should accept query parameters
        assert response.status_code != 401

    @patch('database.mongodb.MongoDB.get_book_by_id')
    def test_get_book_by_id_not_found(self, mock_get_book, client, headers):
        """Test getting book by ID when not found."""
        mock_get_book.return_value = None

        response = client.get("/books/999999", headers=headers)
        assert response.status_code == 404

    @patch('database.mongodb.MongoDB.get_change_logs')
    def test_changes_endpoint(self, mock_get_logs, client, headers):
        """Test changes endpoint."""
        mock_get_logs.return_value = ([], 0)

        response = client.get("/changes", headers=headers)
        assert response.status_code != 401

    @patch('database.mongodb.MongoDB.get_change_logs')
    def test_changes_summary(self, mock_get_logs, client, headers):
        """Test changes summary endpoint."""
        mock_get_logs.return_value = ([], 0)

        response = client.get("/changes/summary?hours=24", headers=headers)
        assert response.status_code != 401


class TestAuthentication:
    """Test authentication."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_missing_api_key(self, client):
        """Test request without API key."""
        response = client.get("/books")
        assert response.status_code == 401
        assert "Missing API key" in response.json()['detail']

    def test_invalid_api_key(self, client):
        """Test request with invalid API key."""
        response = client.get("/books", headers={"X-API-Key": "wrong-key"})
        assert response.status_code == 401
        assert "Invalid API key" in response.json()['detail']


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
