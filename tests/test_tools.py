import pytest

from app.tools.analysis_tool import analyse_results
from app.tools.sql_tool import _validate_sql


class TestSqlValidation:
    def test_valid_select(self):
        assert _validate_sql("SELECT * FROM orders") == "SELECT * FROM orders"

    def test_rejects_insert(self):
        with pytest.raises(ValueError, match="forbidden"):
            _validate_sql("INSERT INTO orders VALUES (1, 2, 3, 4, 5, '2025-01-01')")

    def test_rejects_drop(self):
        with pytest.raises(ValueError, match="forbidden"):
            _validate_sql("DROP TABLE orders")

    def test_rejects_non_select(self):
        with pytest.raises(ValueError, match="Only SELECT"):
            _validate_sql("UPDATE orders SET quantity = 0")

    def test_strips_trailing_semicolon(self):
        assert _validate_sql("SELECT 1;") == "SELECT 1"


class TestAnalyseResults:
    def test_empty_input(self):
        result = analyse_results([])
        assert result["summary"] == "No data to analyse."

    def test_numeric_summary(self):
        rows = [
            {"product": "A", "revenue": 100},
            {"product": "B", "revenue": 200},
            {"product": "C", "revenue": 300},
        ]
        result = analyse_results(rows)
        assert result["row_count"] == 3
        assert "revenue" in result["numeric_summary"]

    def test_categorical_summary(self):
        rows = [
            {"category": "Software", "price": 10},
            {"category": "Software", "price": 20},
            {"category": "DevOps", "price": 15},
        ]
        result = analyse_results(rows)
        assert "Software" in result["categorical_summary"]["category"]
