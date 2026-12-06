from typing import Any

CATALOG: list[dict[str, Any]] = [
    {
        "id": "q01",
        "name": "Simple customer filter by city",
        "category": "simple filter",
        "description": "Filter customers by city without an index on city",
        "sql": "SELECT customer_id, name, email FROM customers WHERE city = '{city}'",
        "variants": [
            {"city": "Coimbatore"},
            {"city": "Vadodara"},
            {"city": "Patna"},
            {"city": "Visakhapatnam"},
            {"city": "Bhopal"},
            {"city": "Thane"},
            {"city": "Indore"},
            {"city": "Nagpur"},
            {"city": "Kanpur"},
            {"city": "Lucknow"},
            {"city": "Delhi"},
            {"city": "Mumbai"},
        ],
    },
    {
        "id": "q02",
        "name": "Multi-condition order filter",
        "category": "multi-condition filter",
        "description": "Filter orders by status and minimum amount",
        "sql": (
            "SELECT order_id, customer_id, order_date, total_amount "
            "FROM orders "
            "WHERE status = '{status}' AND total_amount > {min_amount} "
            "LIMIT {lim}"
        ),
        "variants": [
            {"status": "Returned", "min_amount": 8000, "lim": 10},
            {"status": "Cancelled", "min_amount": 6000, "lim": 20},
            {"status": "Pending", "min_amount": 5000, "lim": 50},
            {"status": "Returned", "min_amount": 3000, "lim": 100},
            {"status": "Cancelled", "min_amount": 2000, "lim": 200},
            {"status": "Shipped", "min_amount": 2500, "lim": 500},
            {"status": "Pending", "min_amount": 1000, "lim": 1000},
            {"status": "Shipped", "min_amount": 500, "lim": 2000},
            {"status": "Delivered", "min_amount": 5000, "lim": 5000},
            {"status": "Delivered", "min_amount": 2000, "lim": 10000},
            {"status": "Delivered", "min_amount": 500, "lim": 25000},
            {"status": "Delivered", "min_amount": 0, "lim": 50000},
        ],
    },
    {
        "id": "q03",
        "name": "Order date range filter",
        "category": "date range",
        "description": "Scan orders within an unindexed order_date window",
        "sql": (
            "SELECT order_id, customer_id, order_date, status, total_amount "
            "FROM orders "
            "WHERE order_date >= '{start}' AND order_date < '{end}'"
        ),
        "variants": [
            {"start": "2024-12-30", "end": "2024-12-31"},
            {"start": "2024-12-24", "end": "2024-12-31"},
            {"start": "2024-12-01", "end": "2024-12-31"},
            {"start": "2024-10-01", "end": "2024-12-31"},
            {"start": "2024-07-01", "end": "2024-12-31"},
            {"start": "2024-01-01", "end": "2024-12-31"},
            {"start": "2023-07-01", "end": "2024-07-01"},
            {"start": "2023-01-01", "end": "2024-07-01"},
            {"start": "2022-07-01", "end": "2024-07-01"},
            {"start": "2022-01-01", "end": "2024-06-01"},
            {"start": "2022-01-01", "end": "2024-10-01"},
            {"start": "2022-01-01", "end": "2025-01-01"},
        ],
    },
    {
        "id": "q04",
        "name": "Top products by price",
        "category": "sort + LIMIT",
        "description": "Filter products by category and sort by price with LIMIT",
        "sql": (
            "SELECT product_id, name, price "
            "FROM products "
            "WHERE category = '{cat}' "
            "ORDER BY price DESC "
            "LIMIT {lim}"
        ),
        "variants": [
            {"cat": "Electronics", "lim": 1},
            {"cat": "Clothing", "lim": 5},
            {"cat": "Books", "lim": 10},
            {"cat": "Sports", "lim": 20},
            {"cat": "Beauty", "lim": 30},
            {"cat": "Toys", "lim": 50},
            {"cat": "Automotive", "lim": 100},
            {"cat": "Home & Kitchen", "lim": 200},
            {"cat": "Grocery", "lim": 300},
            {"cat": "Office", "lim": 500},
            {"cat": "Electronics", "lim": 800},
            {"cat": "Electronics", "lim": 1000},
        ],
    },
    {
        "id": "q05",
        "name": "Order count by status",
        "category": "single-table aggregation",
        "description": "Aggregate order counts and averages grouped by status",
        "sql": (
            "SELECT status, COUNT(*) AS order_count, AVG(total_amount) AS avg_amount "
            "FROM orders "
            "WHERE order_date >= '{since}' "
            "GROUP BY status"
        ),
        "variants": [
            {"since": "2024-12-15"},
            {"since": "2024-11-01"},
            {"since": "2024-09-01"},
            {"since": "2024-07-01"},
            {"since": "2024-04-01"},
            {"since": "2024-01-01"},
            {"since": "2023-10-01"},
            {"since": "2023-07-01"},
            {"since": "2023-01-01"},
            {"since": "2022-07-01"},
            {"since": "2022-04-01"},
            {"since": "2022-01-01"},
        ],
    },
    {
        "id": "q06",
        "name": "City spending above threshold",
        "category": "GROUP BY + HAVING",
        "description": "Aggregate customer spend by city with HAVING filter and sort",
        "sql": (
            "SELECT c.city, COUNT(DISTINCT c.customer_id) AS cust_count, "
            "SUM(o.total_amount) AS total_spend "
            "FROM customers c "
            "JOIN orders o ON o.customer_id = c.customer_id "
            "WHERE o.status = '{status}' "
            "GROUP BY c.city "
            "HAVING SUM(o.total_amount) > {min_spend} "
            "ORDER BY total_spend DESC"
        ),
        "variants": [
            {"status": "Returned", "min_spend": 100000000},
            {"status": "Returned", "min_spend": 5000000},
            {"status": "Cancelled", "min_spend": 3000000},
            {"status": "Pending", "min_spend": 2000000},
            {"status": "Shipped", "min_spend": 2000000},
            {"status": "Returned", "min_spend": 500000},
            {"status": "Cancelled", "min_spend": 500000},
            {"status": "Pending", "min_spend": 100000},
            {"status": "Shipped", "min_spend": 100000},
            {"status": "Delivered", "min_spend": 50000000},
            {"status": "Delivered", "min_spend": 10000000},
            {"status": "Delivered", "min_spend": 0},
        ],
    },
    {
        "id": "q07",
        "name": "Orders joined with customer info",
        "category": "single join",
        "description": "Join orders with customers across narrow to full order_id ranges",
        "sql": (
            "SELECT o.order_id, c.name, c.city, o.order_date, o.total_amount "
            "FROM orders o "
            "JOIN customers c ON c.customer_id = o.customer_id "
            "WHERE o.order_id BETWEEN {lo} AND {hi} AND o.status = '{status}'"
        ),
        "variants": [
            {"lo": 1, "hi": 5, "status": "Delivered"},
            {"lo": 1, "hi": 25, "status": "Delivered"},
            {"lo": 1, "hi": 100, "status": "Shipped"},
            {"lo": 1, "hi": 500, "status": "Pending"},
            {"lo": 1, "hi": 2000, "status": "Cancelled"},
            {"lo": 1, "hi": 10000, "status": "Returned"},
            {"lo": 1, "hi": 25000, "status": "Delivered"},
            {"lo": 1, "hi": 75000, "status": "Shipped"},
            {"lo": 1, "hi": 150000, "status": "Delivered"},
            {"lo": 1, "hi": 250000, "status": "Delivered"},
            {"lo": 1, "hi": 400000, "status": "Delivered"},
            {"lo": 1, "hi": 500000, "status": "Delivered"},
        ],
    },
    {
        "id": "q08",
        "name": "Order line items with order and product",
        "category": "multi-join",
        "description": "Three-table join across order_items, orders, and products",
        "sql": (
            "SELECT oi.item_id, p.name AS product_name, p.category, "
            "oi.quantity, oi.unit_price, o.order_date "
            "FROM order_items oi "
            "JOIN orders o ON o.order_id = oi.order_id "
            "JOIN products p ON p.product_id = oi.product_id "
            "WHERE oi.item_id BETWEEN {lo} AND {hi} AND p.category = '{cat}'"
        ),
        "variants": [
            {"lo": 1, "hi": 10, "cat": "Electronics"},
            {"lo": 1, "hi": 50, "cat": "Clothing"},
            {"lo": 1, "hi": 200, "cat": "Books"},
            {"lo": 1, "hi": 1000, "cat": "Sports"},
            {"lo": 1, "hi": 5000, "cat": "Beauty"},
            {"lo": 1, "hi": 20000, "cat": "Toys"},
            {"lo": 1, "hi": 50000, "cat": "Automotive"},
            {"lo": 1, "hi": 150000, "cat": "Home & Kitchen"},
            {"lo": 1, "hi": 300000, "cat": "Grocery"},
            {"lo": 1, "hi": 600000, "cat": "Office"},
            {"lo": 1, "hi": 900000, "cat": "Electronics"},
            {"lo": 1, "hi": 1250000, "cat": "Electronics"},
        ],
    },
    {
        "id": "q09",
        "name": "Customers exceeding average order spend",
        "category": "nested subquery",
        "description": "Join customers with aggregated orders above scaled overall average",
        "sql": (
            "SELECT c.customer_id, c.name, t.total_spent "
            "FROM customers c "
            "JOIN ("
            "SELECT customer_id, SUM(total_amount) AS total_spent "
            "FROM orders GROUP BY customer_id"
            ") t ON t.customer_id = c.customer_id "
            "WHERE t.total_spent > (SELECT AVG(total_amount) * {mult} FROM orders) "
            "ORDER BY t.total_spent DESC "
            "LIMIT {lim}"
        ),
        "variants": [
            {"mult": 100, "lim": 5},
            {"mult": 50, "lim": 10},
            {"mult": 30, "lim": 20},
            {"mult": 20, "lim": 50},
            {"mult": 15, "lim": 100},
            {"mult": 10, "lim": 200},
            {"mult": 6, "lim": 500},
            {"mult": 4, "lim": 1000},
            {"mult": 2, "lim": 2000},
            {"mult": 1, "lim": 5000},
            {"mult": 0.5, "lim": 10000},
            {"mult": 0.1, "lim": 25000},
        ],
    },
    {
        "id": "q10",
        "name": "Correlated customer order count",
        "category": "correlated subquery",
        "description": "Correlated count of orders for a bounded customer_id range",
        "sql": (
            "SELECT c.customer_id, c.name, "
            "(SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.customer_id) AS order_count "
            "FROM customers c "
            "WHERE c.customer_id BETWEEN {lo} AND {hi} "
            "ORDER BY order_count DESC"
        ),
        "variants": [
            {"lo": 1, "hi": 1},
            {"lo": 1, "hi": 2},
            {"lo": 1, "hi": 3},
            {"lo": 1, "hi": 5},
            {"lo": 1, "hi": 8},
            {"lo": 10, "hi": 19},
            {"lo": 100, "hi": 114},
            {"lo": 500, "hi": 519},
            {"lo": 1000, "hi": 1024},
            {"lo": 5000, "hi": 5029},
            {"lo": 10000, "hi": 10034},
            {"lo": 25000, "hi": 25049},
        ],
    },
    {
        "id": "q11",
        "name": "Customer-wise spending in city",
        "category": "customer-wise spending",
        "description": "Rank customers in a city by total spend",
        "sql": (
            "SELECT c.customer_id, c.name, c.city, "
            "SUM(o.total_amount) AS total_spent, COUNT(o.order_id) AS order_count "
            "FROM customers c "
            "JOIN orders o ON o.customer_id = c.customer_id "
            "WHERE c.city = '{city}' "
            "GROUP BY c.customer_id, c.name, c.city "
            "ORDER BY total_spent DESC"
        ),
        "variants": [
            {"city": "Coimbatore"},
            {"city": "Vadodara"},
            {"city": "Patna"},
            {"city": "Visakhapatnam"},
            {"city": "Bhopal"},
            {"city": "Thane"},
            {"city": "Indore"},
            {"city": "Nagpur"},
            {"city": "Hyderabad"},
            {"city": "Bangalore"},
            {"city": "Delhi"},
            {"city": "Mumbai"},
        ],
    },
    {
        "id": "q12",
        "name": "Product-wise sales by price band",
        "category": "product-wise sales",
        "description": "Units sold and revenue per product within a price range",
        "sql": (
            "SELECT p.product_id, p.name, p.category, "
            "SUM(oi.quantity) AS units_sold, SUM(oi.quantity * oi.unit_price) AS revenue "
            "FROM products p "
            "JOIN order_items oi ON oi.product_id = p.product_id "
            "WHERE p.price BETWEEN {min_price} AND {max_price} "
            "GROUP BY p.product_id, p.name, p.category "
            "ORDER BY revenue DESC "
            "LIMIT {lim}"
        ),
        "variants": [
            {"min_price": 1450, "max_price": 1500, "lim": 10},
            {"min_price": 1350, "max_price": 1500, "lim": 20},
            {"min_price": 1200, "max_price": 1500, "lim": 50},
            {"min_price": 1000, "max_price": 1500, "lim": 100},
            {"min_price": 800, "max_price": 1400, "lim": 200},
            {"min_price": 600, "max_price": 1200, "lim": 300},
            {"min_price": 400, "max_price": 1100, "lim": 500},
            {"min_price": 250, "max_price": 1000, "lim": 1000},
            {"min_price": 100, "max_price": 900, "lim": 2000},
            {"min_price": 50, "max_price": 1200, "lim": 3000},
            {"min_price": 10, "max_price": 1400, "lim": 5000},
            {"min_price": 0, "max_price": 2000, "lim": 10000},
        ],
    },
    {
        "id": "q13",
        "name": "Category-wise revenue",
        "category": "category-wise revenue",
        "description": "Revenue and item count grouped by product category",
        "sql": (
            "SELECT p.category, COUNT(*) AS item_count, "
            "SUM(oi.quantity * oi.unit_price) AS total_revenue "
            "FROM order_items oi "
            "JOIN products p ON p.product_id = oi.product_id "
            "JOIN orders o ON o.order_id = oi.order_id "
            "WHERE o.order_date >= '{since}' "
            "GROUP BY p.category "
            "ORDER BY total_revenue DESC"
        ),
        "variants": [
            {"since": "2024-12-15"},
            {"since": "2024-11-01"},
            {"since": "2024-09-01"},
            {"since": "2024-07-01"},
            {"since": "2024-04-01"},
            {"since": "2024-01-01"},
            {"since": "2023-10-01"},
            {"since": "2023-07-01"},
            {"since": "2023-01-01"},
            {"since": "2022-07-01"},
            {"since": "2022-04-01"},
            {"since": "2022-01-01"},
        ],
    },
    {
        "id": "q14",
        "name": "Order summary statistics",
        "category": "order statistics",
        "description": "Min, max, avg, and sum of order totals for a status",
        "sql": (
            "SELECT COUNT(*) AS cnt, MIN(total_amount) AS min_amt, "
            "MAX(total_amount) AS max_amt, AVG(total_amount) AS avg_amt, "
            "SUM(total_amount) AS sum_amt "
            "FROM orders "
            "WHERE status = '{status}' AND order_date >= '{since}'"
        ),
        "variants": [
            {"status": "Returned", "since": "2024-12-01"},
            {"status": "Cancelled", "since": "2024-10-01"},
            {"status": "Pending", "since": "2024-07-01"},
            {"status": "Shipped", "since": "2024-07-01"},
            {"status": "Returned", "since": "2024-01-01"},
            {"status": "Cancelled", "since": "2023-07-01"},
            {"status": "Pending", "since": "2023-01-01"},
            {"status": "Shipped", "since": "2023-01-01"},
            {"status": "Delivered", "since": "2024-01-01"},
            {"status": "Delivered", "since": "2023-01-01"},
            {"status": "Delivered", "since": "2022-07-01"},
            {"status": "Delivered", "since": "2022-01-01"},
        ],
    },
    {
        "id": "q15",
        "name": "Customer PK lookup",
        "category": "selective filter",
        "description": "Direct primary-key lookup on customers",
        "sql": (
            "SELECT customer_id, name, email, city, created_at "
            "FROM customers "
            "WHERE customer_id = {cid}"
        ),
        "variants": [
            {"cid": 1},
            {"cid": 42},
            {"cid": 500},
            {"cid": 1500},
            {"cid": 5000},
            {"cid": 10000},
            {"cid": 15000},
            {"cid": 25000},
            {"cid": 35000},
            {"cid": 42000},
            {"cid": 48000},
            {"cid": 50000},
        ],
    },
    {
        "id": "q16",
        "name": "Non-selective multi-city customer scan",
        "category": "non-selective filter",
        "description": "Scan customers across expanding sets of unindexed cities",
        "sql": "SELECT customer_id, name, city FROM customers WHERE city IN ({cities})",
        "variants": [
            {"cities": "'Coimbatore'"},
            {"cities": "'Coimbatore', 'Vadodara'"},
            {"cities": "'Coimbatore', 'Vadodara', 'Patna'"},
            {"cities": "'Coimbatore', 'Vadodara', 'Patna', 'Bhopal'"},
            {"cities": "'Pune', 'Kolkata', 'Ahmedabad', 'Jaipur', 'Surat'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai', 'Pune'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai', 'Pune', 'Kolkata', 'Ahmedabad'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai', 'Pune', 'Kolkata', 'Ahmedabad', 'Jaipur', 'Surat'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai', 'Pune', 'Kolkata', 'Ahmedabad', 'Jaipur', 'Surat', 'Lucknow', 'Kanpur'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai', 'Pune', 'Kolkata', 'Ahmedabad', 'Jaipur', 'Surat', 'Lucknow', 'Kanpur', 'Nagpur', 'Indore', 'Thane'"},
            {"cities": "'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai', 'Pune', 'Kolkata', 'Ahmedabad', 'Jaipur', 'Surat', 'Lucknow', 'Kanpur', 'Nagpur', 'Indore', 'Thane', 'Bhopal', 'Visakhapatnam', 'Patna', 'Vadodara', 'Coimbatore'"},
        ],
    },
    {
        "id": "q17",
        "name": "Multi-predicate order lookup",
        "category": "multi-predicate",
        "description": "Combine order_id range, status, date, and amount filters",
        "sql": (
            "SELECT order_id, customer_id, order_date, status, total_amount "
            "FROM orders "
            "WHERE order_id BETWEEN {lo} AND {hi} "
            "AND status = '{status}' "
            "AND total_amount >= {min_amt}"
        ),
        "variants": [
            {"lo": 1, "hi": 20, "status": "Delivered", "min_amt": 100},
            {"lo": 1, "hi": 100, "status": "Shipped", "min_amt": 200},
            {"lo": 1, "hi": 500, "status": "Pending", "min_amt": 300},
            {"lo": 1, "hi": 2000, "status": "Cancelled", "min_amt": 400},
            {"lo": 1, "hi": 10000, "status": "Returned", "min_amt": 500},
            {"lo": 1, "hi": 50000, "status": "Delivered", "min_amt": 1000},
            {"lo": 50001, "hi": 150000, "status": "Delivered", "min_amt": 500},
            {"lo": 100001, "hi": 250000, "status": "Shipped", "min_amt": 200},
            {"lo": 1, "hi": 250000, "status": "Delivered", "min_amt": 100},
            {"lo": 1, "hi": 350000, "status": "Delivered", "min_amt": 50},
            {"lo": 1, "hi": 450000, "status": "Delivered", "min_amt": 0},
            {"lo": 1, "hi": 500000, "status": "Delivered", "min_amt": 0},
        ],
    },
    {
        "id": "q18",
        "name": "Join strategy shift across order ranges",
        "category": "different join patterns",
        "description": "Join order_items with orders from single-order lookup to full scan",
        "sql": (
            "SELECT oi.order_id, oi.product_id, oi.quantity, o.status, o.order_date "
            "FROM order_items oi "
            "JOIN orders o ON o.order_id = oi.order_id "
            "WHERE o.order_id BETWEEN {lo} AND {hi} AND o.status = '{status}'"
        ),
        "variants": [
            {"lo": 1, "hi": 1, "status": "Delivered"},
            {"lo": 1, "hi": 10, "status": "Delivered"},
            {"lo": 1, "hi": 50, "status": "Shipped"},
            {"lo": 1, "hi": 200, "status": "Pending"},
            {"lo": 1, "hi": 1000, "status": "Cancelled"},
            {"lo": 1, "hi": 5000, "status": "Returned"},
            {"lo": 1, "hi": 20000, "status": "Delivered"},
            {"lo": 1, "hi": 50000, "status": "Shipped"},
            {"lo": 100000, "hi": 200000, "status": "Delivered"},
            {"lo": 1, "hi": 250000, "status": "Delivered"},
            {"lo": 1, "hi": 400000, "status": "Delivered"},
            {"lo": 1, "hi": 500000, "status": "Delivered"},
        ],
    },
    {
        "id": "q19",
        "name": "Periodic revenue aggregation and sort",
        "category": "aggregation + sorting",
        "description": "Aggregate order count and revenue by truncated date period",
        "sql": (
            "SELECT DATE_TRUNC('{period}', order_date) AS bucket, "
            "COUNT(*) AS order_count, SUM(total_amount) AS revenue "
            "FROM orders "
            "WHERE order_date >= '{since}' "
            "GROUP BY DATE_TRUNC('{period}', order_date) "
            "ORDER BY bucket DESC"
        ),
        "variants": [
            {"period": "day", "since": "2024-12-20"},
            {"period": "day", "since": "2024-12-01"},
            {"period": "week", "since": "2024-10-01"},
            {"period": "week", "since": "2024-07-01"},
            {"period": "week", "since": "2024-01-01"},
            {"period": "month", "since": "2024-01-01"},
            {"period": "month", "since": "2023-01-01"},
            {"period": "month", "since": "2022-01-01"},
            {"period": "quarter", "since": "2023-01-01"},
            {"period": "quarter", "since": "2022-01-01"},
            {"period": "year", "since": "2023-01-01"},
            {"period": "year", "since": "2022-01-01"},
        ],
    },
    {
        "id": "q20",
        "name": "Large order_items slice",
        "category": "large result set",
        "description": "Fetch expanding slices of order_items by item_id range",
        "sql": (
            "SELECT item_id, order_id, product_id, quantity, unit_price "
            "FROM order_items "
            "WHERE item_id BETWEEN {lo} AND {hi}"
        ),
        "variants": [
            {"lo": 1, "hi": 50},
            {"lo": 1, "hi": 500},
            {"lo": 1, "hi": 2000},
            {"lo": 1, "hi": 10000},
            {"lo": 1, "hi": 25000},
            {"lo": 1, "hi": 50000},
            {"lo": 1, "hi": 100000},
            {"lo": 1, "hi": 250000},
            {"lo": 1, "hi": 500000},
            {"lo": 1, "hi": 750000},
            {"lo": 1, "hi": 1000000},
            {"lo": 1, "hi": 1250000},
        ],
    },
]


def list_templates() -> list[dict[str, Any]]:
    return [
        {k: v for k, v in template.items() if k != "variants"}
        for template in CATALOG
    ]


def render(template_id: str, variant: int | dict[str, Any] = 0) -> str:
    for template in CATALOG:
        if template["id"] == template_id:
            variants = template["variants"]
            if isinstance(variant, int):
                params = variants[variant]
            elif isinstance(variant, dict) and variant in variants:
                params = variant
            else:
                raise ValueError(f"Unknown variant for {template_id}")
            return template["sql"].format(**params)
    raise ValueError(f"Unknown template: {template_id}")
