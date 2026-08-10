# -*- coding: utf-8 -*-
# 增强 dq_full_data.pkl：补充商品元数据、活动分组、门店商品级销售
import os, pickle, time, sys
import mysql.connector
import pandas as pd

t0 = time.time()
BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
SRC = "dq_full_data.pkl"
OUT = "dq_full_data_v2.pkl"

data = pickle.load(open(SRC, "rb"))
stores = data["stores"]
results = data["results"]
bench = data["bench"]
period_start = bench["ss"]
period_end = bench["se"]
days_period = int(bench["sd"])
store_codes = [c for c in stores if c in results]
print(f"Loaded stores with results: {len(store_codes)}")

# 活动商品分组元数据
act = pd.read_excel("基础资料/2026年6-8月爱跑燃动节活动商品清单.xlsx", header=None, skiprows=2)
act_meta = {}
act_codes = set()
for _, row in act.iterrows():
    form = str(row.iloc[0]).strip()
    code = str(row.iloc[2]).strip()
    name = str(row.iloc[3]).strip() if pd.notna(row.iloc[3]) else ""
    if code and code != "nan" and len(code) > 2:
        act_codes.add(code)
        act_meta[code] = {"activity_form": form, "product_name": name}
print(f"activity codes: {len(act_codes)}")

# MySQL 商品级销售与元数据
db_host = os.environ.get("DB_HOST", "")
db_port = int(os.environ.get("DB_PORT", "3306"))
db_user = os.environ.get("DB_USER", "")
db_pass = os.environ.get("DB_PASSWORD", "")
db_name = os.environ.get("DB_NAME", "erpdata")
if not db_host or not db_user or not db_pass:
    print("错误: 请先设置环境变量 DB_HOST / DB_USER / DB_PASSWORD")
    sys.exit(1)
conn = mysql.connector.connect(host=db_host, port=db_port, database=db_name,
                               user=db_user, password=db_pass, charset="utf8",
                               connect_timeout=60, use_pure=True)
print(f"Connected MySQL in {time.time()-t0:.1f}s")

COLS = ["report_date","org_code","product_code","product_name","product_barcode",
        "product_spec","category_big_code","category_big_name","category_mid_code",
        "category_mid_name","brand_name","sales_quantity",
        "tax_included_sales_amount","tax_included_profit_amount"]
prod_meta = {}
store_parts = {}
BATCH = 10
for i in range(0, len(store_codes), BATCH):
    batch = store_codes[i:i+BATCH]
    codes_str = ",".join(["'" + c + "'" for c in batch])
    q = ("SELECT report_date, org_code, product_code, product_name, product_barcode, "
         "product_spec, category_big_code, category_big_name, category_mid_code, "
         "category_mid_name, brand_name, sales_quantity, tax_included_sales_amount, "
         "tax_included_profit_amount "
         "FROM yf_product_sales_detail FORCE INDEX (report_date_index) "
         f"WHERE report_date >= '{period_start}' AND report_date <= '{period_end}' "
         f"AND org_code IN ({codes_str})")
    cur = conn.cursor()
    cur.execute(q)
    rows = cur.fetchall()
    cur.close()
    df = pd.DataFrame(rows, columns=COLS)
    print(f"[{time.time()-t0:.1f}s] batch {i//BATCH}: {len(df)} rows")
    for _, r in df.iterrows():
        pc = str(r.product_code)
        if pc not in prod_meta:
            prod_meta[pc] = {
                "name": str(r.product_name),
                "barcode": str(r.product_barcode) if pd.notna(r.product_barcode) else "",
                "spec": str(r.product_spec) if pd.notna(r.product_spec) else "",
                "cat_big_code": str(r.category_big_code) if pd.notna(r.category_big_code) else "",
                "cat_big_name": str(r.category_big_name) if pd.notna(r.category_big_name) else "",
                "cat_mid_code": str(r.category_mid_code) if pd.notna(r.category_mid_code) else "",
                "cat_mid_name": str(r.category_mid_name) if pd.notna(r.category_mid_name) else "",
                "brand": str(r.brand_name) if pd.notna(r.brand_name) else "",
            }
    for code, ss in df.groupby("org_code", sort=False):
        agg = ss.groupby(["product_code","product_name","product_barcode","product_spec",
                          "category_big_code","category_big_name","category_mid_code",
                          "category_mid_name","brand_name"], dropna=False).agg(
            qty=("sales_quantity","sum"),
            amt=("tax_included_sales_amount","sum"),
            profit=("tax_included_profit_amount","sum")
        ).reset_index()
        store_parts.setdefault(code, []).append(agg)
    del rows, df
conn.close()

store_products = {}
for code, parts in store_parts.items():
    store_products[code] = pd.concat(parts, ignore_index=True)
print(f"prod_meta: {len(prod_meta)}, store_products: {len(store_products)}")

data["act_meta"] = act_meta
data["act_codes"] = act_codes
data["prod_meta"] = prod_meta
data["store_products"] = store_products
data["data_version"] = "v2"
pickle.dump(data, open(OUT, "wb"))
print(f"Saved {OUT} in {time.time()-t0:.1f}s")
