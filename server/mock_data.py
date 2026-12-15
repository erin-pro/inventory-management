"""
Mock data for the Factory Inventory Management System
This module loads sample data from JSON files for inventory items, orders, demand forecasts, and backlog items.
All data is from September 2025 and includes warehouse, category, and date fields for filtering.
"""

import json
import os

# Get the directory where this file is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

def load_json_file(filename):
    """Load data from a JSON file in the data directory"""
    filepath = os.path.join(DATA_DIR, filename)
    with open(filepath, 'r') as f:
        return json.load(f)

# Load all datasets from JSON files
inventory_items = load_json_file('inventory.json')
orders = load_json_file('orders.json')
demand_forecasts = load_json_file('demand_forecasts.json')
backlog_items = load_json_file('backlog_items.json')

# Load spending data
spending_data = load_json_file('spending.json')
spending_summary = spending_data['spending_summary']
monthly_spending = spending_data['monthly_spending']
category_spending = spending_data['category_spending']

# Load transactions
recent_transactions = load_json_file('transactions.json')

# Load purchase orders
purchase_orders = load_json_file('purchase_orders.json')

# Restocking orders are the one dataset the app writes back to disk. The file is
# gitignored and created on first submit, so a missing file just means no orders yet.
RESTOCK_ORDERS_FILE = os.path.join(DATA_DIR, 'restock_orders.json')

def load_restock_orders():
    """Load submitted restocking orders, or an empty list if none exist yet"""
    if not os.path.exists(RESTOCK_ORDERS_FILE):
        return []
    with open(RESTOCK_ORDERS_FILE, 'r') as f:
        return json.load(f)

def save_restock_orders(orders_to_save):
    """Persist restocking orders atomically so a crash mid-write can't corrupt the file"""
    tmp_path = RESTOCK_ORDERS_FILE + '.tmp'
    with open(tmp_path, 'w') as f:
        json.dump(orders_to_save, f, indent=2)
    os.replace(tmp_path, RESTOCK_ORDERS_FILE)

restock_orders = load_restock_orders()

# All data is now loaded from JSON files in the data/ directory
# This allows for easier maintenance and updates of the sample data
