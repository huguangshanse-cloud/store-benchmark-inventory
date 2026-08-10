# Database Schema Reference

## MySQL Connection
- Database: `erpdata`
- Host / Port / User / Password: 从环境变量读取
  - `DB_HOST`
  - `DB_PORT`（默认 3306）
  - `DB_USER`
  - `DB_PASSWORD`
  - `DB_NAME`（默认 erpdata）

## Key Table: yf_product_sales_detail

### Columns
- `report_date` - 营业日期
- `org_code` - 门店编码
- `product_code` - 商品编码
- `product_name` - 商品名称
- `product_barcode` - 商品条码
- `product_spec` - 规格
- `category_big_code` - 大类编码
- `category_big_name` - 大类名称
- `category_mid_code` - 中类编码
- `category_mid_name` - 中类名称
- `brand_name` - 品牌名称
- `sales_quantity` - 销售数量
- `tax_included_sales_amount` - 含税销售额
- `tax_included_profit_amount` - 含税毛利额

### Query Rules
- 表有 `(report_date, org_code)` 联合索引
- 查询必须使用 `FORCE INDEX (report_date_index)`，避免全表扫描
- 按每批 10 个门店分批查询，避免 IN 列表过大

## Excel Input Files

### 门店可用库存查询-YYYYMMDD.xlsx
- `[0]` 编码|组织 - 门店编码
- `[1]` 名称|组织 - 门店名称
- `[2]` 大类编码|品类
- `[3]` 大类名称|品类
- `[4]` 编码|商品 - 商品编码
- `[5]` 名称|商品 - 商品名称
- `[6]` 规格|商品
- `[7]` 可用数量
- `[8]` 库存含税金额

### 2026年6-8月爱跑燃动节活动商品清单.xlsx
- `[0]` 活动形式
- `[2]` 商品编码
- `[3]` 商品名称

### 门店可叫货表格YYYYMM.xlsx
- `[0]` 商品编码
- `[1]` 商品名称
- `[2]` 商品状态（正常/新品/淘汰/清库/暂停）

### 商品主档-YYYYMMDD.xlsx
- `[6]` 条码|商品
- `[25]` 保质期天数
