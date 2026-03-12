# Competitive Analysis Query Templates

These are the default queries run by `scripts/analyze_compete.py`. Each query defines a filter, grouping, and aggregation pattern. The script auto-maps these to actual column names discovered in the CSV.

---

## Query 1: competitor_app_installs

**Purpose:** Count total installations per competitor security product.

```
Filter:  app_name_column CONTAINS any of [competitor_list]
Group:   competitor_name (matched from competitor list)
Aggregate: SUM(install_count_column)
Sort:    install_count DESC
Output:  competitor_installs.csv
```

**Insight:** Which competitor has the largest install footprint?

---

## Query 2: competitor_market_share

**Purpose:** Calculate percentage of total security product installs per competitor.

```
Filter:  app_name_column CONTAINS any of [competitor_list]
Group:   competitor_name
Aggregate: SUM(install_count_column) / TOTAL_INSTALLS * 100
Sort:    market_share_pct DESC
Output:  competitor_market_share.csv
```

**Insight:** What is each competitor's share of the security product landscape?

---

## Query 3: install_trends

**Purpose:** Track competitor installs over time (requires a date column).

```
Filter:  app_name_column CONTAINS any of [competitor_list]
         AND date_column IS NOT NULL
Group:   competitor_name, date_column (by week or month)
Aggregate: SUM(install_count_column)
Sort:    date ASC, competitor_name
Output:  install_trends.csv
```

**Insight:** Are competitors gaining or losing momentum? Which competitor is growing fastest?

---

## Query 4: top_competitor_apps

**Purpose:** Identify the top N specific app names/packages per competitor.

```
Filter:  app_name_column CONTAINS any of [competitor_list]
Group:   app_name_column
Aggregate: SUM(install_count_column)
Sort:    install_count DESC
Limit:   Top 20
Output:  top_competitor_apps.csv
```

**Insight:** What are the most popular specific competitor products?

---

## Query 5: app_category_breakdown

**Purpose:** Group competitor products by category (endpoint, network, identity, cloud, etc.).

```
Filter:  app_name_column CONTAINS any of [competitor_list]
Group:   inferred_category (from app name patterns)
Aggregate: COUNT(DISTINCT app_name), SUM(install_count_column)
Sort:    total_installs DESC
Output:  app_categories.csv
```

**Category inference patterns:**
- Endpoint: "EDR", "endpoint", "falcon", "cortex", "sentinel"
- Network: "firewall", "network", "NGFW", "prisma"
- Identity: "identity", "IAM", "SSO", "okta"
- Cloud: "cloud", "CSPM", "CWPP", "workload"
- Email: "email", "phishing", "proofpoint"

**Insight:** Which security categories have the most competitor activity?

---

## Query 6: user_segment_breakdown

**Purpose:** Cross-tabulate competitor installs by user segment (requires segment column).

```
Filter:  app_name_column CONTAINS any of [competitor_list]
         AND segment_column IS NOT NULL
Group:   competitor_name, segment_column
Aggregate: SUM(install_count_column)
Pivot:   competitor_name as rows, segment as columns
Output:  user_segment_breakdown.csv
```

**Insight:** Which user segments are most susceptible to competitor products?

---

## Query 7: microsoft_vs_competitors

**Purpose:** Direct comparison of Microsoft security product installs vs each competitor.

```
Filter:  app_name_column CONTAINS any of [competitor_list + "Microsoft Defender", "Microsoft Sentinel", "Microsoft Entra"]
Group:   vendor (Microsoft vs each competitor)
Aggregate: SUM(install_count_column)
Sort:    vendor
Output:  ms_vs_competitors.csv
```

**Insight:** How does Microsoft's security suite compare head-to-head?

---

## Query 8: new_competitor_detections

**Purpose:** Find competitor apps appearing for the first time in the current dataset (requires historical comparison or date column).

```
Filter:  app_name_column CONTAINS any of [competitor_list]
         AND date_column >= (max_date - 30 days)
         AND app_name NOT IN previous_period_apps
Group:   app_name_column
Aggregate: COUNT, first_seen_date
Sort:    first_seen_date DESC
Output:  new_detections.csv
```

**Insight:** Are competitors launching new products that are gaining traction?

---

## Custom Queries

Users can define additional queries by passing a JSON file via `--queries custom_queries.json`:

```json
[
  {
    "name": "custom_query_name",
    "description": "What this query answers",
    "filter": "column_name CONTAINS 'value'",
    "group_by": ["column1", "column2"],
    "aggregate": "SUM(column3)",
    "sort": "column3 DESC",
    "limit": 50
  }
]
```
