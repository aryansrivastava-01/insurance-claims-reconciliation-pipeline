-- Automated SQL Validation Checklist
-- Evaluates 10 data-quality, financial tie-out, and date-logic assertions.

-- @name: validation_checklist
SELECT
    1 AS check_id,
    'Row Counts' AS category,
    'Record Count Conservation (Raw = Cleaned + Quarantine)' AS check_name,
    'Variance = 0' AS expected_rule,
    CAST((SELECT COUNT(*) FROM cleaned_claims) + (SELECT COUNT(*) FROM quarantine_claims) AS TEXT)
        || ' / ' || CAST((SELECT COUNT(*) FROM raw_claims) AS TEXT) AS actual_value,
    (SELECT COUNT(*) FROM raw_claims)
        - ((SELECT COUNT(*) FROM cleaned_claims) + (SELECT COUNT(*) FROM quarantine_claims)) AS variance,
    CASE
        WHEN (SELECT COUNT(*) FROM raw_claims) =
             ((SELECT COUNT(*) FROM cleaned_claims) + (SELECT COUNT(*) FROM quarantine_claims))
        THEN 'PASS' ELSE 'FAIL'
    END AS status

UNION ALL

SELECT
    2,
    'Row Counts',
    '100% Row Lineage Disjoint Coverage (No Lost or Double-Counted Raw IDs)',
    'Unmatched Raw IDs = 0',
    CAST((
        SELECT COUNT(*) FROM raw_claims r
        WHERE NOT EXISTS (SELECT 1 FROM cleaned_claims c WHERE c.raw_row_id = r.raw_row_id)
          AND NOT EXISTS (SELECT 1 FROM quarantine_claims q WHERE q.raw_row_id = r.raw_row_id)
    ) AS TEXT) || ' unmatched',
    (
        SELECT COUNT(*) FROM raw_claims r
        WHERE NOT EXISTS (SELECT 1 FROM cleaned_claims c WHERE c.raw_row_id = r.raw_row_id)
          AND NOT EXISTS (SELECT 1 FROM quarantine_claims q WHERE q.raw_row_id = r.raw_row_id)
    ) + (
        SELECT COUNT(*) FROM cleaned_claims c
        INNER JOIN quarantine_claims q ON c.raw_row_id = q.raw_row_id
    ),
    CASE
        WHEN (
            SELECT COUNT(*) FROM raw_claims r
            WHERE NOT EXISTS (SELECT 1 FROM cleaned_claims c WHERE c.raw_row_id = r.raw_row_id)
              AND NOT EXISTS (SELECT 1 FROM quarantine_claims q WHERE q.raw_row_id = r.raw_row_id)
        ) = 0
        AND (
            SELECT COUNT(*) FROM cleaned_claims c
            INNER JOIN quarantine_claims q ON c.raw_row_id = q.raw_row_id
        ) = 0
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    3,
    'Premium Totals',
    'Annual Premium Financial Tie-Out (Raw = Cleaned + Quarantine)',
    'Variance = $0.00',
    PRINTF('$%.2f', (SELECT ROUND(SUM(policy_annual_premium), 2) FROM cleaned_claims)
        + (SELECT ROUND(COALESCE(SUM(policy_annual_premium), 0.0), 2) FROM quarantine_claims)),
    ROUND(
        (SELECT SUM(CAST(policy_annual_premium AS REAL)) FROM raw_claims)
        - ((SELECT SUM(policy_annual_premium) FROM cleaned_claims)
           + (SELECT COALESCE(SUM(policy_annual_premium), 0.0) FROM quarantine_claims)),
        2
    ),
    CASE
        WHEN ABS(
            (SELECT SUM(CAST(policy_annual_premium AS REAL)) FROM raw_claims)
            - ((SELECT SUM(policy_annual_premium) FROM cleaned_claims)
               + (SELECT COALESCE(SUM(policy_annual_premium), 0.0) FROM quarantine_claims))
        ) < 0.01
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    4,
    'Claim Totals',
    'Total Claim Amount Tie-Out (Raw = Cleaned + Quarantine)',
    'Variance = $0.00',
    PRINTF('$%.2f', (SELECT ROUND(SUM(total_claim_amount), 2) FROM cleaned_claims)
        + (SELECT ROUND(COALESCE(SUM(total_claim_amount), 0.0), 2) FROM quarantine_claims)),
    ROUND(
        (SELECT SUM(CAST(total_claim_amount AS REAL)) FROM raw_claims)
        - ((SELECT SUM(total_claim_amount) FROM cleaned_claims)
           + (SELECT COALESCE(SUM(total_claim_amount), 0.0) FROM quarantine_claims)),
        2
    ),
    CASE
        WHEN ABS(
            (SELECT SUM(CAST(total_claim_amount AS REAL)) FROM raw_claims)
            - ((SELECT SUM(total_claim_amount) FROM cleaned_claims)
               + (SELECT COALESCE(SUM(total_claim_amount), 0.0) FROM quarantine_claims))
        ) < 0.01
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    5,
    'Claim Totals',
    'Component Sum Check (total_claim = injury + property + vehicle)',
    'Mismatched Rows = 0',
    CAST((
        SELECT COUNT(*) FROM cleaned_claims
        WHERE total_claim_amount <> (injury_claim + property_claim + vehicle_claim)
    ) AS TEXT) || ' mismatches',
    (
        SELECT COUNT(*) FROM cleaned_claims
        WHERE total_claim_amount <> (injury_claim + property_claim + vehicle_claim)
    ),
    CASE
        WHEN (
            SELECT COUNT(*) FROM cleaned_claims
            WHERE total_claim_amount <> (injury_claim + property_claim + vehicle_claim)
        ) = 0
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    6,
    'Date Logic',
    'Incident On or After Policy Bind Date (incident_date >= policy_bind_date)',
    'Violations in Cleaned = 0',
    CAST((
        SELECT COUNT(*) FROM cleaned_claims
        WHERE DATE(incident_date) < DATE(policy_bind_date)
    ) AS TEXT) || ' violations',
    (
        SELECT COUNT(*) FROM cleaned_claims
        WHERE DATE(incident_date) < DATE(policy_bind_date)
    ),
    CASE
        WHEN (
            SELECT COUNT(*) FROM cleaned_claims
            WHERE DATE(incident_date) < DATE(policy_bind_date)
        ) = 0
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    7,
    'Date Logic',
    'Vehicle Model Year <= Incident Year (auto_year <= YEAR(incident_date))',
    'Violations in Cleaned = 0',
    CAST((
        SELECT COUNT(*) FROM cleaned_claims
        WHERE auto_year > CAST(STRFTIME('%Y', incident_date) AS INTEGER)
    ) AS TEXT) || ' violations',
    (
        SELECT COUNT(*) FROM cleaned_claims
        WHERE auto_year > CAST(STRFTIME('%Y', incident_date) AS INTEGER)
    ),
    CASE
        WHEN (
            SELECT COUNT(*) FROM cleaned_claims
            WHERE auto_year > CAST(STRFTIME('%Y', incident_date) AS INTEGER)
        ) = 0
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    8,
    'Uniqueness',
    'Policy Number Primary Key Uniqueness in Cleaned Table',
    'Duplicate Keys = 0',
    CAST((SELECT COUNT(*) - COUNT(DISTINCT policy_number) FROM cleaned_claims) AS TEXT) || ' duplicates',
    (SELECT COUNT(*) - COUNT(DISTINCT policy_number) FROM cleaned_claims),
    CASE
        WHEN (SELECT COUNT(*) FROM cleaned_claims) = (SELECT COUNT(DISTINCT policy_number) FROM cleaned_claims)
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    9,
    'Nulls & Placeholders',
    'Zero Missing/Placeholder Tokens ("?", empty, NULL) in Cleaned Categorical Fields',
    'Remaining Placeholders = 0',
    CAST((
        SELECT COUNT(*) FROM cleaned_claims
        WHERE collision_type IN ('?', '') OR collision_type IS NULL
           OR property_damage IN ('?', '') OR property_damage IS NULL
           OR police_report_available IN ('?', '') OR police_report_available IS NULL
           OR authorities_contacted IN ('?', '') OR authorities_contacted IS NULL
    ) AS TEXT) || ' remaining',
    (
        SELECT COUNT(*) FROM cleaned_claims
        WHERE collision_type IN ('?', '') OR collision_type IS NULL
           OR property_damage IN ('?', '') OR property_damage IS NULL
           OR police_report_available IN ('?', '') OR police_report_available IS NULL
           OR authorities_contacted IN ('?', '') OR authorities_contacted IS NULL
    ),
    CASE
        WHEN (
            SELECT COUNT(*) FROM cleaned_claims
            WHERE collision_type IN ('?', '') OR collision_type IS NULL
               OR property_damage IN ('?', '') OR property_damage IS NULL
               OR police_report_available IN ('?', '') OR police_report_available IS NULL
               OR authorities_contacted IN ('?', '') OR authorities_contacted IS NULL
        ) = 0
        THEN 'PASS' ELSE 'FAIL'
    END

UNION ALL

SELECT
    10,
    'Domain & Outliers',
    'Non-Negative Umbrella Limit & Positive Annual Premiums in Cleaned Table',
    'Domain Violations = 0',
    CAST((
        SELECT COUNT(*) FROM cleaned_claims
        WHERE umbrella_limit < 0 OR policy_annual_premium <= 0 OR total_claim_amount < 0
    ) AS TEXT) || ' violations',
    (
        SELECT COUNT(*) FROM cleaned_claims
        WHERE umbrella_limit < 0 OR policy_annual_premium <= 0 OR total_claim_amount < 0
    ),
    CASE
        WHEN (
            SELECT COUNT(*) FROM cleaned_claims
            WHERE umbrella_limit < 0 OR policy_annual_premium <= 0 OR total_claim_amount < 0
        ) = 0
        THEN 'PASS' ELSE 'FAIL'
    END;
