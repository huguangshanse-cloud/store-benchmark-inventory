# Database Schema Reference

## MySQL Connection

Set via environment variables: `ERP_DB_HOST`, `ERP_DB_PORT`, `ERP_DB_NAME`, `ERP_DB_USER`, `ERP_DB_PASSWORD`

## Key Tables

### yf_product_sales_detail (Sales detail)
Primary columns used:
- org_code / org_name - store identity
- product_code / product_name - product identity
- sales_quantity - qty sold
- tax_included_sales_amount - sales amount (tax incl)
- tax_included_profit_amount - gross profit (tax incl)
- report_date - business date
- category_big_name - big category (optional)

Filter by: org_code = store_code, report_date BETWEEN start AND end

### 门店可用库存查询-导出YYYYMMDD.xlsx (Inventory snapshot)
Work directory contains files matching this pattern.
Columns: 编码|组织, 名称|组织, 大类编码|品类, 大类名称|品类, 编码|商品, 名称|商品, 规格|商品, 可用数量, 库存含税金额

### 活动商品 (Activity products)
Excel: YYYY年M-M月活动商品清单.xlsx or DB table 活动商品-YYYYMM-YY
Columns: 活动形式, 商品大类, 易服代码, 商品名称, 规格, 零售价, 会员价, 活动价

## Alternative: PostgreSQL

If using PostgreSQL instead of MySQL:
- Table: 销售清单-YYYYMM (monthly partitions)
- Column: 编码|组织, 编码|商品, 数量|销售, 含税金额|销售, 含税毛利|销售, 营业日期
- Requires psycopg2 instead of pymysql
