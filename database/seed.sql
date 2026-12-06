TRUNCATE TABLE order_items, orders, products, customers RESTART IDENTITY CASCADE;

INSERT INTO customers (name, email, city, created_at)
SELECT
    'Customer ' || i,
    'customer' || i || '@example.com',
    (ARRAY[
        'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai',
        'Pune', 'Kolkata', 'Ahmedabad', 'Jaipur', 'Surat',
        'Lucknow', 'Kanpur', 'Nagpur', 'Indore', 'Thane',
        'Bhopal', 'Visakhapatnam', 'Patna', 'Vadodara', 'Coimbatore'
    ])[
        CASE
            WHEN (i % 10) < 3 THEN (i % 3) + 1
            ELSE ((('x' || substr(md5(i::text), 1, 7))::bit(28)::int) % 20) + 1
        END
    ],
    TIMESTAMPTZ '2021-01-01 00:00:00+00'
        + (((('x' || substr(md5((i + 100000)::text), 1, 7))::bit(28)::int) % 1095) || ' days')::INTERVAL
FROM generate_series(1, 50000) AS s(i);

INSERT INTO products (name, category, price, stock)
SELECT
    'Product ' || i,
    (ARRAY[
        'Electronics', 'Clothing', 'Books', 'Home & Kitchen', 'Sports',
        'Beauty', 'Toys', 'Automotive', 'Grocery', 'Office'
    ])[((('x' || substr(md5((i + 200000)::text), 1, 7))::bit(28)::int) % 10) + 1],
    ((500 + ((('x' || substr(md5((i + 300000)::text), 1, 7))::bit(28)::int) % 149500)) / 100.0)::NUMERIC(10, 2),
    ((('x' || substr(md5((i + 400000)::text), 1, 7))::bit(28)::int) % 500) + 1
FROM generate_series(1, 10000) AS s(i);

INSERT INTO orders (customer_id, order_date, status, total_amount)
SELECT
    CASE
        WHEN (i % 10) < 4 THEN (((i::BIGINT * 1009) % 2000)::INT) + 1
        WHEN (i % 10) < 7 THEN 2001 + (((i::BIGINT * 3571) % 10000)::INT)
        ELSE 12001 + (((i::BIGINT * 7919) % 38000)::INT)
    END,
    TIMESTAMPTZ '2022-01-01 00:00:00+00'
        + (((((i::BIGINT * 2654435761) % 94608000) + 94608000) % 94608000) || ' seconds')::INTERVAL,
    CASE
        WHEN ((i::BIGINT * 2654435761) % 100) < 60 THEN 'Delivered'
        WHEN ((i::BIGINT * 2654435761) % 100) < 75 THEN 'Shipped'
        WHEN ((i::BIGINT * 2654435761) % 100) < 85 THEN 'Pending'
        WHEN ((i::BIGINT * 2654435761) % 100) < 93 THEN 'Cancelled'
        ELSE 'Returned'
    END,
    0
FROM generate_series(1, 500000) AS s(i);

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT
    item.order_id,
    p.product_id,
    item.quantity,
    p.price
FROM (
    SELECT
        (((j::BIGINT - 1) * 2) / 5 + 1)::INT AS order_id,
        (((j::BIGINT * 1301 + (j::BIGINT / 5) * 37) % 10000)::INT) + 1 AS product_id,
        (((j::BIGINT * 7 + (j::BIGINT / 3)) % 5)::INT) + 1 AS quantity
    FROM generate_series(1, 1250000) AS s(j)
) item
JOIN products p ON p.product_id = item.product_id;

UPDATE orders o
SET total_amount = agg.total
FROM (
    SELECT order_id, SUM(quantity * unit_price) AS total
    FROM order_items
    GROUP BY order_id
) agg
WHERE o.order_id = agg.order_id;
