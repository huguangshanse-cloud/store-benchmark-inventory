# Database Schema Reference

## Connection
- Host: your_pg_host, Port: 5432
- Database: 易服数据库, User: postgres

## Key Tables

### 销售清单-YYYYMM (Monthly sales detail)
Fields (16 cols):
- [0] 编码|组织 - store org code
- [1] 名称|组织 - store name
- [2] 经营模式
- [3] 流水号
- [4] 编码|商品 - product code
- [5] 名称|商品 - product name
- [6] 条码|商品
- [7] 规格|商品
- [8] 单位|商品
- [9] 数量|销售 - sales qty
- [10] 含税金额|销售 - sales amount (tax incl)
- [11] 含税毛利|销售 - gross profit (tax incl)
- [12] 实收金额
- [13] 营业日期 - business date
- [14] 销售时间
- [15] 促销类型

Filter by: 编码|组织 = store_code
Filter by date: 营业日期 between start and end

### 进销存-YYYYMM (Purchase/Sales/Inventory monthly)
Fields (41 cols):
- [2] 编码|组织
- [4] 编码|商品
- [5] 名称|商品
- [11] 数量|期末 - ending qty
- [12] 含税金额|期末 - ending amount

### 活动商品-YYYYMM-YY (Activity products for a period)
Fields (10 cols):
- [0] 活动形式
- [1] 商品大类
- [2] 易服代码 (product code)
- [3] 商品名称

### 门店组织表 (Store org hierarchy)
Fields (23 cols):
- [0] 组织编码
- [2] 组织名称 - store name
- [3] 组织形态 - org type (e.g., 3-门店)

## Inventory Excel File
Work directory contains files matching pattern: 门店可用库存查询-*-导出*.xlsx
Columns: 编码|组织, 名称|组织, 大类编码|品类, 大类名称|品类, 编码|商品, 名称|商品, 规格|商品, 可用数量, 库存含税金额
Store code is in column 编码|组织 (store-level granularity).
