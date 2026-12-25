SELECT COUNT(*) AS delivered_orders_all_16_weeks
        FROM delivered_orders;

SELECT
            city_clean AS city,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_amount), 2) AS total_refunds,
            ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
            RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS rank_num
        FROM delivered_orders
        WHERE since_launch = 1
        GROUP BY city_clean
        ORDER BY net_gmv DESC;

SELECT
            COUNT(*) AS total_orders_since_launch,
            SUM(is_night) AS night_orders_since_launch,
            ROUND(100.0 * SUM(is_night) / COUNT(*), 4) AS night_order_share_pct
        FROM delivered_orders
        WHERE since_launch = 1;

SELECT
            time_band,
            COUNT(*) AS orders,
            ROUND(AVG(gmv), 2) AS avg_gmv_aov,
            ROUND(AVG(gmv - refund_amount), 2) AS avg_net_gmv
        FROM delivered_orders
        WHERE since_launch = 1
        GROUP BY time_band
        ORDER BY time_band DESC;

SELECT
            time_band,
            COUNT(*) AS orders,
            SUM(on_time) AS on_time_orders,
            ROUND(100.0 * AVG(on_time), 2) AS on_time_pct,
            ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
            ROUND(AVG(promised_minutes), 2) AS avg_promised_min
        FROM delivered_orders
        WHERE since_launch = 1
        GROUP BY time_band
        ORDER BY time_band DESC;

WITH night_store_cost_total AS (
            SELECT SUM(night_store_cost) AS total_fixed_store_cost
            FROM store_nights
        ),
        order_agg AS (
            SELECT
                time_band,
                is_night,
                COUNT(*) AS orders,
                SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
                SUM(0.22 * (gmv - refund_amount - discount) + delivery_fee) AS net_revenue_after_refund_gm,
                SUM(rider_cost_per_order) AS rider_cost,
                SUM(packaging_cost) AS packaging_cost
            FROM delivered_orders
            WHERE since_launch = 1
            GROUP BY time_band, is_night
        )
        SELECT
            o.time_band,
            o.orders,
            ROUND(o.net_revenue / o.orders, 2) AS net_rev_per_order,
            ROUND(o.rider_cost / o.orders, 2) AS rider_cost_per_order,
            ROUND(o.packaging_cost / o.orders, 2) AS packaging_per_order,
            ROUND(CASE WHEN o.is_night = 1 THEN n.total_fixed_store_cost / o.orders ELSE 0.0 END, 2) AS store_cost_per_order,
            ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - CASE WHEN o.is_night = 1 THEN n.total_fixed_store_cost ELSE 0.0 END) / o.orders, 2) AS cm_per_order,
            ROUND((o.net_revenue_after_refund_gm - o.rider_cost - o.packaging_cost - CASE WHEN o.is_night = 1 THEN n.total_fixed_store_cost ELSE 0.0 END) / o.orders, 2) AS cm_per_order_after_refund_gm,
            ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - CASE WHEN o.is_night = 1 THEN n.total_fixed_store_cost ELSE 0.0 END, 2) AS total_cm
        FROM order_agg o
        CROSS JOIN night_store_cost_total n
        ORDER BY o.is_night DESC;

WITH city_fixed AS (
            SELECT city, SUM(night_store_cost) AS fixed_cost
            FROM store_nights
            GROUP BY city
        ),
        city_orders AS (
            SELECT
                city_clean AS city,
                COUNT(*) AS night_orders,
                SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
                SUM(rider_cost_per_order) AS rider_cost,
                SUM(packaging_cost) AS packaging_cost
            FROM delivered_orders
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY city_clean
        )
        SELECT
            o.city,
            o.night_orders,
            ROUND(o.net_revenue / o.night_orders, 2) AS net_rev_per_order,
            ROUND(o.rider_cost / o.night_orders, 2) AS rider_cost_per_order,
            ROUND(o.packaging_cost / o.night_orders, 2) AS packaging_per_order,
            ROUND(f.fixed_cost / o.night_orders, 2) AS store_cost_per_order,
            ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - f.fixed_cost) / o.night_orders, 2) AS cm_per_night_order,
            ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - f.fixed_cost, 2) AS total_night_cm
        FROM city_orders o
        JOIN city_fixed f ON o.city = f.city
        ORDER BY cm_per_night_order ASC;

WITH cust_night AS (
            SELECT customer_id, COUNT(*) AS n_night_orders
            FROM delivered_orders
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS night_customers,
            SUM(CASE WHEN n_night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
            ROUND(100.0 * SUM(CASE WHEN n_night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
        FROM cust_night;

SELECT
            time_band,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_amount), 2) AS refunded_gmv,
            ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_gmv_pct,
            ROUND(100.0 * SUM(is_refunded) / COUNT(*), 2) AS refund_rate_orders_pct
        FROM delivered_orders
        WHERE since_launch = 1
        GROUP BY time_band
        ORDER BY time_band DESC;

SELECT
            COUNT(*) AS raw_rows,
            COUNT(DISTINCT order_id) AS unique_order_ids,
            COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
        FROM raw_orders;

SELECT
            COUNT(*) AS raw_utc_rows,
            SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS rows_ending_Z
        FROM raw_orders
        WHERE source_system = 'legacy_pos';

WITH user_night AS (
            SELECT
                e.customer_id,
                e.experiment_group,
                COALESCE(COUNT(d.order_id), 0) AS night_orders
            FROM experiment_assignment e
            LEFT JOIN delivered_orders d
                ON e.customer_id = d.customer_id
                AND d.since_launch = 1
                AND d.is_night = 1
            GROUP BY e.customer_id, e.experiment_group
        ),
        grp AS (
            SELECT
                experiment_group,
                COUNT(*) AS assigned_users,
                SUM(night_orders) AS total_night_orders,
                1.0 * SUM(night_orders) / COUNT(*) AS night_orders_per_user
            FROM user_night
            GROUP BY experiment_group
        )
        SELECT
            experiment_group,
            assigned_users,
            total_night_orders,
            ROUND(night_orders_per_user, 6) AS night_orders_per_user
        FROM grp
        ORDER BY experiment_group DESC;
