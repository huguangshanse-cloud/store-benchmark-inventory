---
name: store-benchmark-inventory
description: Store benchmarking inventory analysis for chain convenience stores. Use when user asks for inventory analysis with benchmark store, store-vs-store comparison, or inventory optimization reports. Triggers on 门店对标库存分析, 库存对标, 标杆门店分析, 门店库存对比. Connects to MySQL (erpdata) for sales data and reads Excel files for inventory/activity products. Outputs PDF report with 10-chapter structure including hot-selling product benchmarking.
---

# Store Benchmark Inventory Analysis

## Workflow

### Step 1: Collect Parameters

Ask user for three inputs in sequence:

1. Benchmark store code
2. Analysis date range (YYYY-MM-DD)
3. Target store codes (comma-separated for batch)

Do not proceed until all confirmed.

### Step 2: Load Data

Run scripts/analyze_and_report.py or replicate logic inline.

DB: MySQL host=your_mysql_host port=3306 db=erpdata user=your_user

Key rules:
- Discover column names at runtime from cur.description
- Inventory preference: Excel file matching 门店可用库存 in workdir > DB 进销存 table
- Filter sales by 编码|组织 and 营业日期
- For stores outside the Excel inventory region, fall back to DB 进销存

### Step 3: Compute Metrics

Per store: sales totals/margins, inventory totals/SKU count, SKU active rate, stock/sales ratio, GMROI, zero-sale/negative counts, activity stock rate, top 50 products.

### Step 4: Generate PDF Report

**All report content must be in Chinese.** Headings, table labels, descriptions, conclusions, and recommendations throughout the report must use Chinese text. The only exceptions are numeric values and standard abbreviations (GMROI, SKU).
**Table header background: WHITE (colors.white), no color.** **Benchmark column label: dynamically derived from the actual benchmark store name in the pickle, never hardcoded.**
**Section 4.7 MUST include a zero-sale (non-moving) product list table** (products with inventory qty > 0 but zero sales during the period, up to 20 rows showing product name, stock qty, stock amount).
**Section 5.1 MUST include a negative inventory product list table** (product name, negative qty, negative amount, up to 20 rows).
**Section 4.6 MUST include a slow-turnover product list table** (products with estimated turnover >100 days, with product name, stock qty, stock amount, turnover days, up to 20 rows).
These tables are generated from the Excel inventory file by filtering for items with available qty < 0 (neg) and computing td = float(qty)/max(0.001, daily_qty/isk) > 100 (slow).

 