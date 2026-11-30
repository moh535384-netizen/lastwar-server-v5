-- Migration: 002_seed_data.sql
-- Seed shop items

BEGIN TRANSACTION;

INSERT OR IGNORE INTO shop_items
    (item_id, name, category, cost_currency, cost_amount, reward_type, reward_data, limit_per_day)
VALUES
    ('res_small', 'Resource Pack S', 'resources', 'gold', 1000,
     'resources', '{"wood":50000,"food":50000,"iron":50000}', 10),
    ('res_large', 'Resource Pack L', 'resources', 'gold', 5000,
     'resources', '{"wood":250000,"food":250000,"iron":250000}', 5),
    ('gem_pack', 'Gem Pack', 'premium', 'gold', 10000,
     'gems', '{"gems":500}', 3);

COMMIT;
