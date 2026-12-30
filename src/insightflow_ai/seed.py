"""Insert a small, deterministic commerce dataset for local development."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select

from insightflow_ai.database import get_session_factory
from insightflow_ai.models import Customer, Order, OrderItem, Product

CUSTOMERS = [
    {"name": "Aarav Sharma", "email": "aarav@example.com", "city": "Pune"},
    {"name": "Mira Patel", "email": "mira@example.com", "city": "Mumbai"},
    {"name": "Rohan Desai", "email": "rohan@example.com", "city": "Nashik"},
    {"name": "Ananya Iyer", "email": "ananya@example.com", "city": "Bengaluru"},
    {"name": "Kabir Mehta", "email": "kabir@example.com", "city": "Pune"},
]

PRODUCTS = [
    {"sku": "ELC-001", "name": "Wireless Mouse", "category": "Electronics", "price": Decimal("799.00")},
    {"sku": "ELC-002", "name": "Mechanical Keyboard", "category": "Electronics", "price": Decimal("2499.00")},
    {"sku": "ELC-003", "name": "USB-C Hub", "category": "Electronics", "price": Decimal("1599.00")},
    {"sku": "HOM-001", "name": "Desk Lamp", "category": "Home", "price": Decimal("1199.00")},
    {"sku": "HOM-002", "name": "Office Chair", "category": "Home", "price": Decimal("8999.00")},
    {"sku": "STA-001", "name": "Notebook Set", "category": "Stationery", "price": Decimal("299.00")},
]

# Each order references a customer and a list of (product SKU, quantity, purchase-time price).
ORDERS = [
    {"customer": "aarav@example.com", "status": "paid", "date": datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc), "items": [("ELC-001", 2, "799.00"), ("STA-001", 1, "299.00")]},
    {"customer": "mira@example.com", "status": "shipped", "date": datetime(2026, 12, 3, 12, 30, tzinfo=timezone.utc), "items": [("ELC-002", 1, "2499.00")]},
    {"customer": "rohan@example.com", "status": "paid", "date": datetime(2026, 12, 5, 9, 15, tzinfo=timezone.utc), "items": [("HOM-001", 2, "1199.00"), ("STA-001", 3, "299.00")]},
    {"customer": "ananya@example.com", "status": "cancelled", "date": datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc), "items": [("HOM-002", 1, "8999.00")]},
    {"customer": "kabir@example.com", "status": "paid", "date": datetime(2026, 12, 10, 11, 45, tzinfo=timezone.utc), "items": [("ELC-003", 1, "1599.00"), ("ELC-001", 1, "799.00")]},
    {"customer": "aarav@example.com", "status": "shipped", "date": datetime(2026, 12, 12, 16, 20, tzinfo=timezone.utc), "items": [("HOM-002", 1, "8999.00")]},
    {"customer": "mira@example.com", "status": "pending", "date": datetime(2026, 12, 15, 8, 10, tzinfo=timezone.utc), "items": [("STA-001", 5, "299.00")]},
    {"customer": "rohan@example.com", "status": "paid", "date": datetime(2026, 12, 18, 13, 5, tzinfo=timezone.utc), "items": [("ELC-002", 1, "2499.00"), ("ELC-003", 1, "1599.00")]},
]


def seed_database() -> None:
    """Insert sample records once; refuse to mix with an existing dataset."""
    with get_session_factory().begin() as session:
        existing_counts = {
            model.__tablename__: session.scalar(
                select(func.count()).select_from(model)
            )
            for model in (Customer, Product, Order, OrderItem)
        }

        if any(existing_counts.values()):
            print(
                "Seed skipped: at least one business table already contains data. "
                f"Current row counts: {existing_counts}"
            )
            return

        customers = [Customer(**record) for record in CUSTOMERS]
        products = [Product(**record) for record in PRODUCTS]
        session.add_all(customers + products)
        session.flush()

        customers_by_email = {customer.email: customer for customer in customers}
        products_by_sku = {product.sku: product for product in products}

        for order_record in ORDERS:
            order = Order(
                customer=customers_by_email[order_record["customer"]],
                status=order_record["status"],
                ordered_at=order_record["date"],
            )
            for sku, quantity, price in order_record["items"]:
                order.items.append(
                    OrderItem(
                        product=products_by_sku[sku],
                        quantity=quantity,
                        unit_price=Decimal(price),
                    )
                )
            session.add(order)

        print(
            "Seed completed: "
            f"{len(customers)} customers, {len(products)} products, "
            f"{len(ORDERS)} orders, "
            f"{sum(len(order['items']) for order in ORDERS)} order items."
        )


if __name__ == "__main__":
    seed_database()
