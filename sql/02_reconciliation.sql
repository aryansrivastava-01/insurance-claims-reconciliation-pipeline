-- SQL Reconciliation Queries: Raw vs Cleaned vs Quarantine Tables

-- 1. Overall Portfolio Tie-Out (Counts, Premiums, and Claims)
-- @name: overall_reconciliation
WITH raw_agg AS (
    SELECT
        COUNT(*) AS row_count,
        ROUND(SUM(COALESCE(CAST(policy_annual_premium AS REAL), 0.0)), 2) AS total_premium,
        ROUND(SUM(COALESCE(CAST(total_claim_amount AS REAL), 0.0)), 2) AS total_claim_amount,
        ROUND(SUM(COALESCE(CAST(injury_claim AS REAL), 0.0)), 2) AS total_injury_claim,
        ROUND(SUM(COALESCE(CAST(property_claim AS REAL), 0.0)), 2) AS total_property_claim,
        ROUND(SUM(COALESCE(CAST(vehicle_claim AS REAL), 0.0)), 2) AS total_vehicle_claim
    FROM raw_claims
),
clean_agg AS (
    SELECT
        COUNT(*) AS row_count,
        ROUND(SUM(policy_annual_premium), 2) AS total_premium,
        ROUND(SUM(total_claim_amount), 2) AS total_claim_amount,
        ROUND(SUM(injury_claim), 2) AS total_injury_claim,
        ROUND(SUM(property_claim), 2) AS total_property_claim,
        ROUND(SUM(vehicle_claim), 2) AS total_vehicle_claim
    FROM cleaned_claims
),
quar_agg AS (
    SELECT
        COUNT(*) AS row_count,
        ROUND(COALESCE(SUM(policy_annual_premium), 0.0), 2) AS total_premium,
        ROUND(COALESCE(SUM(total_claim_amount), 0.0), 2) AS total_claim_amount,
        ROUND(COALESCE(SUM(injury_claim), 0.0), 2) AS total_injury_claim,
        ROUND(COALESCE(SUM(property_claim), 0.0), 2) AS total_property_claim,
        ROUND(COALESCE(SUM(vehicle_claim), 0.0), 2) AS total_vehicle_claim
    FROM quarantine_claims
)
SELECT
    'Record Count' AS metric,
    raw_agg.row_count AS raw_value,
    clean_agg.row_count AS cleaned_value,
    quar_agg.row_count AS quarantine_value,
    raw_agg.row_count - (clean_agg.row_count + quar_agg.row_count) AS variance
FROM raw_agg, clean_agg, quar_agg
UNION ALL
SELECT
    'Total Annual Premium ($)',
    raw_agg.total_premium,
    clean_agg.total_premium,
    quar_agg.total_premium,
    ROUND(raw_agg.total_premium - (clean_agg.total_premium + quar_agg.total_premium), 2)
FROM raw_agg, clean_agg, quar_agg
UNION ALL
SELECT
    'Total Claim Amount ($)',
    raw_agg.total_claim_amount,
    clean_agg.total_claim_amount,
    quar_agg.total_claim_amount,
    ROUND(raw_agg.total_claim_amount - (clean_agg.total_claim_amount + quar_agg.total_claim_amount), 2)
FROM raw_agg, clean_agg, quar_agg
UNION ALL
SELECT
    'Injury Claim Total ($)',
    raw_agg.total_injury_claim,
    clean_agg.total_injury_claim,
    quar_agg.total_injury_claim,
    ROUND(raw_agg.total_injury_claim - (clean_agg.total_injury_claim + quar_agg.total_injury_claim), 2)
FROM raw_agg, clean_agg, quar_agg
UNION ALL
SELECT
    'Property Claim Total ($)',
    raw_agg.total_property_claim,
    clean_agg.total_property_claim,
    quar_agg.total_property_claim,
    ROUND(raw_agg.total_property_claim - (clean_agg.total_property_claim + quar_agg.total_property_claim), 2)
FROM raw_agg, clean_agg, quar_agg
UNION ALL
SELECT
    'Vehicle Claim Total ($)',
    raw_agg.total_vehicle_claim,
    clean_agg.total_vehicle_claim,
    quar_agg.total_vehicle_claim,
    ROUND(raw_agg.total_vehicle_claim - (clean_agg.total_vehicle_claim + quar_agg.total_vehicle_claim), 2)
FROM raw_agg, clean_agg, quar_agg;


-- 2. State-Level Reconciliation (Raw vs Cleaned + Quarantine)
-- @name: reconciliation_by_state
WITH raw_state AS (
    SELECT
        TRIM(policy_state) AS policy_state,
        COUNT(*) AS raw_count,
        ROUND(SUM(CAST(policy_annual_premium AS REAL)), 2) AS raw_premium,
        ROUND(SUM(CAST(total_claim_amount AS REAL)), 2) AS raw_claims
    FROM raw_claims
    GROUP BY TRIM(policy_state)
),
clean_state AS (
    SELECT
        policy_state,
        COUNT(*) AS cleaned_count,
        ROUND(SUM(policy_annual_premium), 2) AS cleaned_premium,
        ROUND(SUM(total_claim_amount), 2) AS cleaned_claims
    FROM cleaned_claims
    GROUP BY policy_state
),
quar_state AS (
    SELECT
        policy_state,
        COUNT(*) AS quarantine_count,
        ROUND(COALESCE(SUM(policy_annual_premium), 0.0), 2) AS quarantine_premium,
        ROUND(COALESCE(SUM(total_claim_amount), 0.0), 2) AS quarantine_claims
    FROM quarantine_claims
    GROUP BY policy_state
)
SELECT
    r.policy_state,
    r.raw_count,
    COALESCE(c.cleaned_count, 0) AS cleaned_count,
    COALESCE(q.quarantine_count, 0) AS quarantine_count,
    r.raw_count - (COALESCE(c.cleaned_count, 0) + COALESCE(q.quarantine_count, 0)) AS count_variance,
    r.raw_premium,
    COALESCE(c.cleaned_premium, 0.0) AS cleaned_premium,
    COALESCE(q.quarantine_premium, 0.0) AS quarantine_premium,
    ROUND(r.raw_premium - (COALESCE(c.cleaned_premium, 0.0) + COALESCE(q.quarantine_premium, 0.0)), 2) AS premium_variance,
    r.raw_claims,
    COALESCE(c.cleaned_claims, 0.0) AS cleaned_claims,
    COALESCE(q.quarantine_claims, 0.0) AS quarantine_claims,
    ROUND(r.raw_claims - (COALESCE(c.cleaned_claims, 0.0) + COALESCE(q.quarantine_claims, 0.0)), 2) AS claim_variance
FROM raw_state r
LEFT JOIN clean_state c ON r.policy_state = c.policy_state
LEFT JOIN quar_state q ON r.policy_state = q.policy_state
ORDER BY r.policy_state;


-- 3. Incident-Type Reconciliation (Raw vs Cleaned + Quarantine)
-- @name: reconciliation_by_incident_type
WITH raw_inc AS (
    SELECT
        TRIM(incident_type) AS incident_type,
        COUNT(*) AS raw_count,
        ROUND(SUM(CAST(policy_annual_premium AS REAL)), 2) AS raw_premium,
        ROUND(SUM(CAST(total_claim_amount AS REAL)), 2) AS raw_claims
    FROM raw_claims
    GROUP BY TRIM(incident_type)
),
clean_inc AS (
    SELECT
        incident_type,
        COUNT(*) AS cleaned_count,
        ROUND(SUM(policy_annual_premium), 2) AS cleaned_premium,
        ROUND(SUM(total_claim_amount), 2) AS cleaned_claims
    FROM cleaned_claims
    GROUP BY incident_type
),
quar_inc AS (
    SELECT
        incident_type,
        COUNT(*) AS quarantine_count,
        ROUND(COALESCE(SUM(policy_annual_premium), 0.0), 2) AS quarantine_premium,
        ROUND(COALESCE(SUM(total_claim_amount), 0.0), 2) AS quarantine_claims
    FROM quarantine_claims
    GROUP BY incident_type
)
SELECT
    r.incident_type,
    r.raw_count,
    COALESCE(c.cleaned_count, 0) AS cleaned_count,
    COALESCE(q.quarantine_count, 0) AS quarantine_count,
    r.raw_count - (COALESCE(c.cleaned_count, 0) + COALESCE(q.quarantine_count, 0)) AS count_variance,
    r.raw_premium,
    COALESCE(c.cleaned_premium, 0.0) AS cleaned_premium,
    COALESCE(q.quarantine_premium, 0.0) AS quarantine_premium,
    ROUND(r.raw_premium - (COALESCE(c.cleaned_premium, 0.0) + COALESCE(q.quarantine_premium, 0.0)), 2) AS premium_variance,
    r.raw_claims,
    COALESCE(c.cleaned_claims, 0.0) AS cleaned_claims,
    COALESCE(q.quarantine_claims, 0.0) AS quarantine_claims,
    ROUND(r.raw_claims - (COALESCE(c.cleaned_claims, 0.0) + COALESCE(q.quarantine_claims, 0.0)), 2) AS claim_variance
FROM raw_inc r
LEFT JOIN clean_inc c ON r.incident_type = c.incident_type
LEFT JOIN quar_inc q ON r.incident_type = q.incident_type
ORDER BY r.raw_count DESC;
