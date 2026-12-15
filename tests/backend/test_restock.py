"""
Tests for restocking API endpoints.
"""
import pytest

import main
import mock_data


@pytest.fixture
def isolated_restock_orders(tmp_path, monkeypatch):
    """Point restock order persistence at a temp file and start from an empty order list."""
    orders_file = tmp_path / "restock_orders.json"
    monkeypatch.setattr(mock_data, "RESTOCK_ORDERS_FILE", str(orders_file))
    # main holds a reference to the same list object, so mutate it in place
    saved = list(main.restock_orders)
    main.restock_orders.clear()
    yield orders_file
    main.restock_orders.clear()
    main.restock_orders.extend(saved)


class TestRestockRecommendations:
    """Test suite for restock recommendation endpoint."""

    def test_get_recommendations_structure(self, client):
        """Test the recommendation response structure."""
        response = client.get("/api/restock/recommendations?budget=50000")
        assert response.status_code == 200

        data = response.json()
        for field in ["budget", "total_cost", "remaining_budget", "full_restock_cost", "items", "unfunded"]:
            assert field in data
        assert len(data["items"]) > 0

        item = data["items"][0]
        for field in ["sku", "name", "warehouse", "unit_cost", "shortfall",
                      "recommended_quantity", "line_total", "lead_time_days", "trend"]:
            assert field in item

    def test_recommendations_within_budget(self, client):
        """Test that recommended spend never exceeds the budget."""
        for budget in [0, 100, 5000, 50000, 1000000]:
            data = client.get(f"/api/restock/recommendations?budget={budget}").json()
            assert data["total_cost"] <= budget + 0.01
            assert abs(data["total_cost"] + data["remaining_budget"] - budget) < 0.01
            assert abs(sum(i["line_total"] for i in data["items"]) - data["total_cost"]) < 0.01

    def test_recommendation_quantities_capped_at_shortfall(self, client):
        """Test that no item is recommended beyond its shortfall."""
        data = client.get("/api/restock/recommendations?budget=10000000").json()
        for item in data["items"]:
            assert 0 < item["recommended_quantity"] <= item["shortfall"]
            assert abs(item["line_total"] - item["recommended_quantity"] * item["unit_cost"]) < 0.01

    def test_shortfall_calculation(self, client):
        """Test shortfall = forecasted demand + reorder point - on hand."""
        data = client.get("/api/restock/recommendations?budget=10000000").json()
        for item in data["items"] + data["unfunded"]:
            expected = item["forecasted_demand"] + item["reorder_point"] - item["quantity_on_hand"]
            assert item["shortfall"] == expected
            assert item["shortfall"] > 0

    def test_unlimited_budget_funds_everything(self, client):
        """Test that a budget above full restock cost funds every shortfall completely."""
        data = client.get("/api/restock/recommendations?budget=10000000").json()
        assert data["unfunded"] == []
        assert abs(data["total_cost"] - data["full_restock_cost"]) < 0.01
        for item in data["items"]:
            assert item["recommended_quantity"] == item["shortfall"]

    def test_zero_budget_funds_nothing(self, client):
        """Test that a zero budget recommends nothing."""
        data = client.get("/api/restock/recommendations?budget=0").json()
        assert data["items"] == []
        assert len(data["unfunded"]) > 0
        assert data["total_cost"] == 0

    def test_increasing_trend_prioritized(self, client):
        """Test that increasing-demand items are funded before stable or decreasing ones."""
        data = client.get("/api/restock/recommendations?budget=10000000").json()
        rank = {"increasing": 0, "stable": 1, "decreasing": 2}
        ranks = [rank[i["trend"].lower()] for i in data["items"]]
        assert ranks == sorted(ranks)

    def test_leftover_budget_funds_cheaper_items(self, client):
        """Test that budget left after a partial fill still funds cheaper lower-priority items."""
        # Just above the cheapest candidate's unit cost, but far below any full shortfall
        full = client.get("/api/restock/recommendations?budget=10000000").json()["items"]
        cheapest = min(full, key=lambda i: i["unit_cost"])
        data = client.get(f"/api/restock/recommendations?budget={cheapest['unit_cost']}").json()
        assert any(i["sku"] == cheapest["sku"] for i in data["items"])

    def test_recommendations_by_warehouse(self, client):
        """Test filtering recommendations by warehouse."""
        data = client.get("/api/restock/recommendations?budget=10000000&warehouse=Tokyo").json()
        assert len(data["items"]) > 0
        for item in data["items"] + data["unfunded"]:
            assert item["warehouse"] == "Tokyo"

    def test_lead_time_by_warehouse(self, client):
        """Test that lead time follows the destination warehouse."""
        expected = {"San Francisco": 3, "London": 7, "Tokyo": 10}
        data = client.get("/api/restock/recommendations?budget=10000000").json()
        for item in data["items"]:
            assert item["lead_time_days"] == expected[item["warehouse"]]

    def test_negative_budget_rejected(self, client):
        """Test that a negative budget returns 400."""
        response = client.get("/api/restock/recommendations?budget=-1")
        assert response.status_code == 400


class TestRestockOrders:
    """Test suite for restock order endpoints."""

    def test_get_restock_orders_empty(self, client, isolated_restock_orders):
        """Test getting restock orders when none exist."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client, isolated_restock_orders):
        """Test submitting a restock order."""
        payload = {"budget": 20000, "items": [{"sku": "TMP-201", "quantity": 10}, {"sku": "SRV-301", "quantity": 5}]}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert len(order["items"]) == 2
        # Prices come from inventory: 10 x 89.50 + 5 x 445.00
        assert abs(order["total_cost"] - 3120.0) < 0.01
        # TMP-201 ships to London (7 days), SRV-301 to Tokyo (10); order uses the slowest
        assert order["lead_time_days"] == 10
        assert "T" in order["expected_delivery"]

    def test_created_order_appears_in_list(self, client, isolated_restock_orders):
        """Test that a submitted order is returned by GET."""
        created = client.post("/api/restock-orders", json={"items": [{"sku": "PSU-501", "quantity": 12}]}).json()
        orders = client.get("/api/restock-orders").json()
        assert [o["id"] for o in orders] == [created["id"]]

    def test_create_restock_order_persists_to_file(self, client, isolated_restock_orders):
        """Test that submitted orders are written to disk."""
        import json
        client.post("/api/restock-orders", json={"items": [{"sku": "PSU-501", "quantity": 12}]})
        assert isolated_restock_orders.exists()
        saved = json.loads(isolated_restock_orders.read_text())
        assert len(saved) == 1
        assert saved[0]["items"][0]["sku"] == "PSU-501"

    def test_create_restock_order_unknown_sku(self, client, isolated_restock_orders):
        """Test that an unknown SKU returns 400 and saves nothing."""
        response = client.post("/api/restock-orders", json={"items": [{"sku": "NOPE-999", "quantity": 1}]})
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]
        assert not isolated_restock_orders.exists()

    def test_create_restock_order_over_budget(self, client, isolated_restock_orders):
        """Test that an order exceeding its stated budget is rejected."""
        response = client.post("/api/restock-orders", json={"budget": 100, "items": [{"sku": "SRV-302", "quantity": 1}]})
        assert response.status_code == 400

    def test_create_restock_order_invalid_quantity(self, client, isolated_restock_orders):
        """Test that zero quantity fails validation."""
        response = client.post("/api/restock-orders", json={"items": [{"sku": "PSU-501", "quantity": 0}]})
        assert response.status_code == 422

    def test_create_restock_order_empty_items(self, client, isolated_restock_orders):
        """Test that an order with no items fails validation."""
        response = client.post("/api/restock-orders", json={"items": []})
        assert response.status_code == 422
