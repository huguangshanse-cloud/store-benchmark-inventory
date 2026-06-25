---
name: store-benchmark-inventory
description: Store benchmarking inventory analysis for chain convenience stores. Use when user asks for inventory analysis with benchmark store, store-vs-store comparison, or inventory optimization reports. Triggers on 门店对标库存分析, 库存对标, 标杆门店分析, 门店库存对比. Connects to MySQL for sales data and reads Excel inventory snapshots. Outputs PDF report with 10-chapter structure including hot-selling product benchmarking, negative inventory list (5.1), slow-turnover list (4.6), and zero-sale list (4.7).
---

# Store Benchmark Inventory Analysis

## Prerequisites

Install dependencies:
```
pip install pymysql pandas openpyxl reportlab PyPDF2
```

Set environment variables before use:
```
set ERP_DB_HOST=your_mysql_host
set ERP_DB_PORT=3306
set ERP_DB_NAME=erpdata
set ERP_DB_USER=your_user
set ERP_DB_PASSWORD=your_password
```

## Workflow

### Step 1: Collect Parameters

Ask user for three inputs in sequence:

1. Benchmark store code
2. Analysis date range (YYYY-MM-DD)
3. Target store codes (comma-separated for batch)

Do not proceed until all confirmed.

### Step 2: Load Data

Run `scripts/analyze_and_report.py` or replicate logic inline. The script reads MySQL for sales data and Excel files for inventory/activity products.

### Step 3: Compute Metrics

Per store compute: sales totals/margins, inventory totals/SKU count, SKU active rate, stock/sales ratio, GMROI, zero-sale/negative counts, activity stock rate, top 50 products.

### Step 4: Generate PDF Report

Follow the 10-chapter template in `references/report_outline.md`.

**Section 4.6** MUST include a slow-turnover product list (turnover >100 days, up to 20 rows).
**Section 4.7** MUST include a zero-sale (non-moving) product list (qty>0, zero sales, up to 20 rows).
**Section 5.1** MUST include a negative inventory product list (product name, negative qty, negative amount, up to 20 rows).

**Table formatting**: Table header background = white (colors.white). Benchmark column label must be dynamically derived from the actual benchmark store name, never hardcoded.

**Layout rule**: Content must flow continuously without half-page blanks. Minimize PageBreak usage.

Fonts: SimSun (body), SimHei (headings) from C:/Windows/Fonts/. Money: X.X万 when >=10000. A4, 10-12mm margins. All report content in Chinese.

### Step 5: Save Output

1. Create folder YYYYMMDDHHmm under workdir
2. Save PDF as 库存管理分析报告_CODE_NAME.pdf
3. Batch: one PDF per target store

## Data Sources

- Sales: MySQL table yf_product_sales_detail, filter by org_code and report_date
- Inventory: Excel file matching 门店可用库存查询-导出*.xlsx in workdir
- Activity: Excel file 2026年6-8月爱跑燃动节活动商品清单.xlsx or DB table 活动商品-YYYYMM-YY
- Key columns: org_code, product_code, product_name, sales_quantity, tax_included_sales_amount, tax_included_profit_amount, report_date

## Notes

- Excel inventory has 900+ SKU detail per store. DB 进销存 is monthly aggregated, prefer Excel.
- Sales tables may be in MySQL as a single table (yf_product_sales_detail) or PostgreSQL monthly partitions (销售清单-YYYYMM). Adjust accordingly.
- Store names from 门店组织表 or inventory 名称|组织 column.
- Negative inventory = data error to flag.
- Low active rate (~15-20%) normal for large-SKU stores over short periods.
