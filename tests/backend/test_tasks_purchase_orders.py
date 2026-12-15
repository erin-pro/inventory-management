"""
Tests for task and purchase order API endpoints.
"""
import pytest

import main


@pytest.fixture
def isolated_tasks():
    """Start from an empty task list and restore it afterwards."""
    # Endpoints hold a reference to the same list object, so mutate it in place
    saved = list(main.tasks)
    main.tasks.clear()
    yield main.tasks
    main.tasks.clear()
    main.tasks.extend(saved)


@pytest.fixture
def isolated_purchase_orders():
    """Start from an empty purchase order list and restore it afterwards."""
    saved = list(main.purchase_orders)
    main.purchase_orders.clear()
    yield main.purchase_orders
    main.purchase_orders.clear()
    main.purchase_orders.extend(saved)


def valid_po_payload(**overrides):
    payload = {
        "backlog_item_id": "1",
        "supplier_name": "Acme Filters",
        "quantity": 350,
        "unit_cost": 12.5,
        "expected_delivery_date": "2025-11-01",
        "notes": "Expedite"
    }
    payload.update(overrides)
    return payload


class TestTaskEndpoints:
    """Test suite for task endpoints."""

    def test_get_tasks_empty(self, client, isolated_tasks):
        """Test listing tasks when none exist."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client, isolated_tasks):
        """Test creating a task returns it as pending with a string id."""
        response = client.post("/api/tasks", json={"title": "  Audit stock  ", "priority": "high", "dueDate": "2025-10-20"})
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == "Audit stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2025-10-20"
        assert task["status"] == "pending"
        assert task["id"].startswith("task-")

    def test_created_tasks_listed_newest_first(self, client, isolated_tasks):
        """Test new tasks appear at the top of the list."""
        first = client.post("/api/tasks", json={"title": "First", "dueDate": "2025-10-20"}).json()
        second = client.post("/api/tasks", json={"title": "Second", "dueDate": "2025-10-21"}).json()

        ids = [t["id"] for t in client.get("/api/tasks").json()]
        assert ids == [second["id"], first["id"]]
        assert first["priority"] == "medium"

    @pytest.mark.parametrize("payload", [
        {"title": "", "dueDate": "2025-10-20"},
        {"title": "Bad priority", "priority": "urgent", "dueDate": "2025-10-20"},
        {"title": "Bad date", "dueDate": "not-a-date"},
        {"title": "Missing date"},
    ])
    def test_create_task_invalid(self, client, isolated_tasks, payload):
        """Test invalid task payloads are rejected."""
        response = client.post("/api/tasks", json=payload)
        assert response.status_code == 422

    def test_toggle_task(self, client, isolated_tasks):
        """Test toggling flips status both ways."""
        task = client.post("/api/tasks", json={"title": "Toggle me", "dueDate": "2025-10-20"}).json()

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.json()["status"] == "pending"

    def test_delete_task(self, client, isolated_tasks):
        """Test deleting a task removes it."""
        task = client.post("/api/tasks", json={"title": "Delete me", "dueDate": "2025-10-20"}).json()

        response = client.delete(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["id"] == task["id"]
        assert client.get("/api/tasks").json() == []

    def test_toggle_and_delete_unknown_task(self, client, isolated_tasks):
        """Test unknown task ids return 404."""
        assert client.patch("/api/tasks/task-999").status_code == 404
        assert client.delete("/api/tasks/task-999").status_code == 404


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client, isolated_purchase_orders):
        """Test creating a PO returns the full record."""
        response = client.post("/api/purchase-orders", json=valid_po_payload())
        assert response.status_code == 201

        po = response.json()
        assert po["id"].startswith("PO-")
        assert po["backlog_item_id"] == "1"
        assert po["supplier_name"] == "Acme Filters"
        assert po["quantity"] == 350
        assert po["unit_cost"] == 12.5
        assert po["expected_delivery_date"] == "2025-11-01"
        assert po["status"] == "Pending"
        assert po["notes"] == "Expedite"

    def test_get_purchase_order_by_backlog_item(self, client, isolated_purchase_orders):
        """Test fetching a created PO by its backlog item id."""
        created = client.post("/api/purchase-orders", json=valid_po_payload()).json()

        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 200
        assert response.json() == created

    def test_get_purchase_order_not_found(self, client, isolated_purchase_orders):
        """Test a backlog item without a PO returns 404."""
        assert client.get("/api/purchase-orders/1").status_code == 404

    def test_backlog_reflects_purchase_order(self, client, isolated_purchase_orders):
        """Test backlog items expose the linked PO id after creation."""
        before = {b["id"]: b for b in client.get("/api/backlog").json()}
        assert before["1"]["has_purchase_order"] is False
        assert before["1"]["purchase_order_id"] is None

        created = client.post("/api/purchase-orders", json=valid_po_payload()).json()

        after = {b["id"]: b for b in client.get("/api/backlog").json()}
        assert after["1"]["has_purchase_order"] is True
        assert after["1"]["purchase_order_id"] == created["id"]
        assert after["2"]["purchase_order_id"] is None

    def test_duplicate_purchase_order_rejected(self, client, isolated_purchase_orders):
        """Test a second PO for the same backlog item is rejected."""
        client.post("/api/purchase-orders", json=valid_po_payload())
        response = client.post("/api/purchase-orders", json=valid_po_payload())
        assert response.status_code == 400
        assert "already has a purchase order" in response.json()["detail"]

    def test_purchase_order_unknown_backlog_item(self, client, isolated_purchase_orders):
        """Test a PO for an unknown backlog item returns 404."""
        response = client.post("/api/purchase-orders", json=valid_po_payload(backlog_item_id="999"))
        assert response.status_code == 404

    @pytest.mark.parametrize("overrides", [
        {"quantity": 0},
        {"unit_cost": -1},
        {"supplier_name": ""},
        {"expected_delivery_date": "next week"},
    ])
    def test_purchase_order_invalid(self, client, isolated_purchase_orders, overrides):
        """Test invalid PO payloads are rejected."""
        response = client.post("/api/purchase-orders", json=valid_po_payload(**overrides))
        assert response.status_code == 422
