# dq_pipeline.py - ?????? - ???????
# ??:
#   python dq_pipeline.py --district "\u6e56\u5dde\u5fb7\u4e00|\u6e56\u5dde\u5fb7\u4e8c" --bench 32851212
#   python dq_pipeline.py --district "\u53f0\u5dde" --bench XXXXXXXX
# \u53c2\u6570:
#   --district  \u95e8\u5e97\u540d\u79f0\u7b5b\u9009\u5173\u952e\u8bcd(\u591a\u4e2a\u7528|), \u9ed8\u8ba4 "\u6e56\u5dde\u5fb7\u4e00|\u6e56\u5dde\u5fb7\u4e8c"
#   --bench     \u6807\u6746\u95e8\u5e97\u7f16\u7801, \u9ed8\u8ba4 32851212
#   --start     \u5206\u6790\u8d77\u59cb\u65e5\u671f, \u9ed8\u8ba4 2026-06-15
#   --end       \u5206\u6790\u622a\u6b62\u65e5\u671f, \u9ed8\u8ba4 2026-07-14
#   --output    pkl\u8f93\u51fa\u8def\u5f84, \u9ed8\u8ba4 dq_full_data.pkl
# \u4e34\u65f6\u6587\u4ef6: \u811a\u672c\u81ea\u884c\u6e05\u7406
import time, os, pickle, zipfile, xml.etree.ElementTree as ET, csv, sys, io, re
import mysql.connector
import pandas as pd
from datetime import datetime
import glob

t0 = time.time()
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ---- \u89e3\u6790\u53c2\u6570 ----
import argparse
parser = argparse.ArgumentParser(description="\u7247\u533a\u5e93\u5b58\u5bf9\u6807\u6570\u636e\u63d0\u53d6\u4e0e\u8ba1\u7b97")
parser.add_argument("--district", default="\u6e56\u5dde\u5fb7\u4e00|\u6e56\u5dde\u5fb7\u4e8c", help="\u95e8\u5e97\u540d\u79f0\u7b5b\u9009\u5173\u952e\u8bcd(\u591a\u4e2a\u7528|)")
parser.add_argument("--bench", default="32851212", help="\u6807\u6746\u95e8\u5e97\u7f16\u7801")
parser.add_argument("--start", default="2026-06-15", help="\u5206\u6790\u8d77\u59cb\u65e5\u671f")
parser.add_argument("--end", default="2026-07-14", help="\u5206\u6790\u622a\u6b62\u65e5\u671f")
parser.add_argument("--output", default="dq_full_data.pkl", help="pkl\u8f93\u51fa\u8def\u5f84")
parser.add_argument("--inventory", default="", help="库存快照文件名(默认自动选取最新)")
args = parser.parse_args()

# ---- 自动选取最新库存快照 ----
inv_file = args.inventory
if not inv_file:
    candidates = sorted(glob.glob('门店可用库存查询-*.xlsx'), reverse=True)
    filtered = [f for f in candidates if re.match(r'门店可用库存查询-\d{8}\.xlsx$', f)]
    if filtered:
        inv_file = filtered[0]
    else:
        print('错误: 未找到匹配 门店可用库存查询-YYYYMMDD.xlsx 的库存文件')
        sys.exit(1)
print(f'[{time.time()-t0:.1f}s] 库存文件: {inv_file}')

district_pattern = args.district
bench_code = args.bench
date_start = args.start
date_end = args.end
output_pkl = args.output

d1 = datetime.strptime(date_start, "%Y-%m-%d")
d2 = datetime.strptime(date_end, "%Y-%m-%d")
days_period = (d2 - d1).days + 1

print(f"[{time.time()-t0:.1f}s] \u5f00\u59cb - \u7247\u533a:{district_pattern} \u6807\u6746:{bench_code} \u5468\u671f:{date_start}~{date_end}({days_period}\u5929)")

# ---- Step 1: \u4ece\u5e93\u5b58\u6587\u4ef6\u63d0\u53d6\u7247\u533a\u95e8\u5e97\u5217\u8868 ----
ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
z = zipfile.ZipFile(inv_file)
stores_dq = {}
store_codes = []
with z.open("xl/worksheets/sheet1.xml") as fh:
    context = ET.iterparse(fh, events=("end",))
    for event, elem in context:
        if elem.tag == f"{{{ns}}}row":
            cells = []
            for c in elem:
                ie = c.find(f"{{{ns}}}is")
                if ie is not None:
                    te = ie.find(f"{{{ns}}}t")
                    val = te.text if te is not None else ""
                else:
                    val = ""
                cells.append(val)
            code = cells[0] if cells else ""
            name = cells[1] if len(cells) > 1 else ""
            nc = name.replace("(\u72ec\u7acb)","").replace("\uff08\u72ec\u7acb\uff09","")
            if re.search(district_pattern, nc):
                if code not in stores_dq:
                    stores_dq[code] = nc
                    store_codes.append(code)
            elem.clear()
z.close()
print(f"[{time.time()-t0:.1f}s] \u7247\u533a\u95e8\u5e97: {len(stores_dq)}\u5bb6")
if len(stores_dq) == 0:
    print(f"\u9519\u8bef: \u672a\u627e\u5230\u5339\u914d '{district_pattern}' \u7684\u95e8\u5e97, \u8bf7\u68c0\u67e5 --district \u53c2\u6570")
    sys.exit(1)

# ---- Step 2: \u4ece\u5e93\u5b58\u6587\u4ef6\u63d0\u53d6\u7247\u533a\u95e8\u5e97\u7684\u5e93\u5b58\u6570\u636e ----
# \u5199\u4e34\u65f6CSV\u5230%TEMP%, \u518d\u7528pd.read_csv\u81ea\u52a8\u8bc6\u522b\u6570\u503c\u5217
tmp_csv = os.path.join(os.environ.get("TEMP", os.path.dirname(os.path.abspath(__file__))), f"dq_inv_temp_{int(time.time())}.csv")
z = zipfile.ZipFile(inv_file)
code_set = set(store_codes)
with z.open("xl/worksheets/sheet1.xml") as fh, open(tmp_csv, "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    header_written = False
    context = ET.iterparse(fh, events=("end",))
    for event, elem in context:
        if elem.tag == f"{{{ns}}}row":
            cells = []
            for c in elem:
                ie = c.find(f"{{{ns}}}is")
                if ie is not None:
                    te = ie.find(f"{{{ns}}}t")
                    val = te.text if te is not None else ""
                else:
                    v_node = c.find(f"{{{ns}}}v")
                    if v_node is not None and v_node.text:
                        val = v_node.text
                    else:
                        val = ""
                cells.append(val)
            code = cells[0] if cells else ""
            if code in code_set:
                if not header_written:
                    writer.writerow([f"col_{i}" for i in range(len(cells))])
                    header_written = True
                writer.writerow(cells)
            elem.clear()
    z.close()

inv_full = pd.read_csv(tmp_csv, low_memory=False)
os.remove(tmp_csv)

inv_data = {}
for code in store_codes:
    mask = inv_full.iloc[:,0].astype(str) == code
    inv_data[code] = inv_full[mask].copy()
del inv_full
print(f"[{time.time()-t0:.1f}s] \u5e93\u5b58\u5206\u95e8\u5e97\u5b8c\u6210")

# ---- Step 3a: \u52a0\u8f7d\u53ef\u53eb\u8d27\u5546\u54c1\u6e05\u5355 ----
print(f"[{time.time()-t0:.1f}s] \u52a0\u8f7d\u53ef\u53eb\u8d27\u5546\u54c1\u6e05\u5355...")
import zipfile as _zf, xml.etree.ElementTree as _ET
_zns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_z = _zf.ZipFile("\u95e8\u5e97\u53ef\u53eb\u8d27\u8868\u683c202608.xlsx")
_ss_xml = _ET.fromstring(_z.read("xl/sharedStrings.xml"))
_ss = []
for _si in _ss_xml:
    _t = _si.find(f"{{{_zns}}}t")
    _ss.append(_t.text if _t is not None else "")

_prod_status = {}  # product_code -> status
_prod_status_by_name = {}  # name -> status (dedup)
_prod_code_to_name = {}  # product_code -> name
_line_cnt = 0
with _z.open("xl/worksheets/sheet1.xml") as _fh:
    _ctx = _ET.iterparse(_fh, events=("end",))
    for _event, _elem in _ctx:
        if _elem.tag == f"{{{_zns}}}row":
            _cells = []
            for _c in _elem:
                _vn = _c.find(f"{{{_zns}}}v")
                _ct = _c.get("t", "")
                if _vn is not None and _vn.text:
                    if _ct == "s":
                        _idx = int(_vn.text)
                        _cells.append(_ss[_idx] if _idx < len(_ss) else "")
                    else:
                        _cells.append(_vn.text)
                else:
                    _cells.append("")
            if _line_cnt > 0 and len(_cells) >= 3:
                _code = str(_cells[0]).strip()
                _status = str(_cells[2]).strip()
                if _code and _status:
                    _prod_status[_code] = _status
                    if _code not in _prod_code_to_name and len(_cells) > 1:
                        _prod_code_to_name[_code] = str(_cells[1]).strip()
            if _line_cnt > 0 and len(_cells) >= 2:
                _name = str(_cells[1]).strip()
                if _name and _name not in _prod_status_by_name:
                    _prod_status_by_name[_name] = _status if _code and _status else "unknown"
                if _code and _code not in _prod_code_to_name:
                    _prod_code_to_name[_code] = _name
                if _name:
                    if _name not in _prod_status_by_name:
                        _prod_status_by_name[_name] = _status
            _line_cnt += 1
            _elem.clear()
_z.close()
print(f"[{time.time()-t0:.1f}s] \u53ef\u53eb\u8d27: {len(_prod_status)}\u4e2a\u5546\u54c1")
_status_counts = {}
for _s in _prod_status.values():
    _status_counts[_s] = _status_counts.get(_s, 0) + 1
print(f"  \u72b6\u6001\u5206\u5e03: {_status_counts}")

# ---- Step 3b: \u8ba1\u7b97\u5404\u95e8\u5e97\u53ef\u53eb\u8d27\u6307\u6807 ----
store_callable = {}
for code in store_codes:
    inv_df = inv_data.get(code)
    if inv_df is None or len(inv_df) == 0:
        store_callable[code] = {"total_sku": 0, "callable_sku": 0, "callable_pct": 0.0,
                                 "by_status": {s: 0 for s in ["\u6b63\u5e38","\u65b0\u54c1","\u6dd8\u6c70","\u6e05\u5e93","\u6682\u505c"]},
                                 "prov_total_callable": len(_prod_status),
                                 "prov_callable_pct": 0.0,
                                 "prov_total_callable_by_name": len(_prod_status_by_name),
                                 "prov_callable_name_pct": 0.0}
        continue
    _inv_codes = set(inv_df.iloc[:, 4].astype(str).unique())
    _total_sku = len(_inv_codes)
    _callable_sku = sum(1 for c in _inv_codes if c.zfill(5) in _prod_status)
    # Count unique callable names matched
    _matched_callable_names = set()
    for c in _inv_codes:
        _z5 = c.zfill(5)
        if _z5 in _prod_status:
            _cn = _prod_code_to_name.get(_z5, "")
            if _cn:
                _matched_callable_names.add(_cn)
    _callable_matched_names = len(_matched_callable_names)
    _by_status = {s: 0 for s in ["\u6b63\u5e38","\u65b0\u54c1","\u6dd8\u6c70","\u6e05\u5e93","\u6682\u505c"]}
    for c in _inv_codes:
        _s = _prod_status.get(c.zfill(5), "")
        if _s in _by_status:
            _by_status[_s] += 1
    store_callable[code] = {
        "total_sku": _total_sku,
        "callable_sku": _callable_sku,
        "callable_pct": _callable_sku / _total_sku * 100 if _total_sku > 0 else 0.0,
        "by_status": _by_status,
        "prov_total_callable": len(_prod_status),
        "prov_callable_pct": _callable_sku / len(_prod_status) * 100 if len(_prod_status) > 0 else 0.0,
        "prov_total_callable_by_name": len(_prod_status_by_name),
        "prov_callable_name_pct": _callable_matched_names / len(_prod_status_by_name) * 100 if len(_prod_status_by_name) > 0 else 0.0,
    }
print(f"[{time.time()-t0:.1f}s] \u53ef\u53eb\u8d27\u6307\u6807\u8ba1\u7b97\u5b8c\u6210")

# ---- Step 3: \u5546\u54c1\u4e3b\u6863(\u4fdd\u8d28\u671f) ----
wb = pd.read_excel("\u5546\u54c1\u4e3b\u6863-20260715.xlsx", header=0)
shelf_map = {}
for _, row in wb.iterrows():
    bc = str(row.iloc[6]) if pd.notna(row.iloc[6]) else ""
    days = int(row.iloc[25]) if pd.notna(row.iloc[25]) else 0
    if bc and days > 0:
        shelf_map[bc] = days
print(f"[{time.time()-t0:.1f}s] \u4fdd\u8d28\u671f: {len(shelf_map)}\u6761\u7801")

# ---- Step 4: \u6d3b\u52a8\u5546\u54c1\u6e05\u5355 ----
act = pd.read_excel("2026\u5e746-8\u6708\u7231\u8dd1\u71c3\u52a8\u8282\u6d3b\u52a8\u5546\u54c1\u6e05\u5355.xlsx", header=None, skiprows=2)
act_codes = set()
for _, row in act.iterrows():
    c = str(row.iloc[2]).strip()
    if c and c != "nan" and len(c) > 2:
        act_codes.add(c)
print(f"[{time.time()-t0:.1f}s] \u6d3b\u52a8\u5546\u54c1: {len(act_codes)}\u4e2a")

# ---- Step 5: MySQL \u9500\u552e\u6570\u636e ----
print(f"[{time.time()-t0:.1f}s] \u8fde\u63a5MySQL...")
db_host = os.environ.get("DB_HOST", "")
db_user = os.environ.get("DB_USER", "")
db_pass = os.environ.get("DB_PASSWORD", "")
if not db_host or not db_user or not db_pass:
    print("错误: 请先设置环境变量 DB_HOST / DB_USER / DB_PASSWORD")
    sys.exit(1)
conn = mysql.connector.connect(
    host=db_host, port=int(os.environ.get("DB_PORT", "3306")),
    database=os.environ.get("DB_NAME", "erpdata"),
    user=db_user, password=db_pass,
    charset="utf8", connect_timeout=60, use_pure=True
)
print(f"[{time.time()-t0:.1f}s] \u5df2\u8fde\u63a5")

BATCH = 10
all_sales = []
for i in range(0, len(store_codes), BATCH):
    batch = store_codes[i:i+BATCH]
    codes_str = ",".join(["'" + c + "'" for c in batch])
    t1 = time.time()
    q = ("SELECT report_date, org_code, product_code, product_name, product_barcode, "
         "sales_quantity, tax_included_sales_amount, tax_included_profit_amount, "
         "category_big_code, category_big_name "
         f"FROM yf_product_sales_detail FORCE INDEX (report_date_index) "
         f"WHERE report_date >= '{date_start}' AND report_date <= '{date_end}' "
         f"AND org_code IN ({codes_str})")
    cur = conn.cursor()
    cur.execute(q)
    rows = cur.fetchall()
    cur.close()
    cols = ["report_date","org_code","product_code","product_name","product_barcode",
            "sales_quantity","tax_included_sales_amount","tax_included_profit_amount",
            "category_big_code","category_big_name"]
    df = pd.DataFrame(rows, columns=cols)
    all_sales.append(df)
    print(f"[{time.time()-t0:.1f}s] \u6279\u6b21{i//BATCH}: {len(rows)}\u884c ({time.time()-t1:.1f}s)")
    del rows, df

conn.close()
sales_df = pd.concat(all_sales, ignore_index=True)
del all_sales
print(f"[{time.time()-t0:.1f}s] \u603b\u9500\u552e: {len(sales_df)}\u884c")

# ---- Step 6: \u8ba1\u7b97\u95e8\u5e97\u6307\u6807 ----
results = {}
for code in store_codes:
    ss = sales_df[sales_df.org_code == code]
    si = inv_data.get(code, pd.DataFrame())
    if len(ss) == 0 or len(si) == 0:
        continue

    col_qty = si.columns[7]
    col_amt = si.columns[8]
    col_code = si.columns[4]
    col_name = si.columns[5]

    tot_amt = float(ss.tax_included_sales_amount.sum() or 0)
    tot_profit = float(ss.tax_included_profit_amount.sum() or 0)
    tot_qty = float(ss.sales_quantity.sum() or 0)
    margin = (tot_profit / tot_amt * 100) if tot_amt > 0 else 0
    daily_sale = tot_amt / days_period

    sold_codes = {str(c) for c in ss.product_code.unique() if pd.notna(c)}
    inv_codes = set(si[col_code].astype(str).unique())
    inv_amt = float(si[col_amt].sum() or 0)
    isk = len(inv_codes)
    ar = (len(sold_codes) / isk * 100) if isk > 0 else 0
    ssr = (inv_amt / daily_sale) if daily_sale > 0 else 999
    negc = int((si[col_qty].astype(float) < 0).sum())
    gmroi = (tot_profit / inv_amt) if inv_amt > 0 else 0

    act_stocked = 0
    for ac_code in act_codes:
        matched = si[si[col_code].astype(str) == ac_code]
        if len(matched) > 0 and float(matched[col_qty].sum()) > 0:
            act_stocked += 1
    act_cov = act_stocked / len(act_codes) * 100 if act_codes else 0

    top50 = ss.groupby(["product_code","product_name"]).agg(
        qty=("sales_quantity","sum"),
        amt=("tax_included_sales_amount","sum"),
        profit=("tax_included_profit_amount","sum")
    ).reset_index().sort_values("amt", ascending=False).head(50)

    top_list = []
    barcodes = {}
    for _, tr in top50.iterrows():
        pc = str(tr.product_code)
        m2 = ss[ss.product_code == pc]
        bc = str(m2.iloc[0].product_barcode) if len(m2) > 0 and pd.notna(m2.iloc[0].product_barcode) else ""
        if pc not in barcodes:
            barcodes[pc] = bc
        stock_sub = si[si[col_code].astype(str) == pc]
        stock_qty = float(stock_sub[col_qty].sum()) if len(stock_sub) > 0 else 0
        stock_amt = float(stock_sub[col_amt].sum()) if len(stock_sub) > 0 else 0
        pm = (float(tr.profit) / float(tr.amt) * 100) if float(tr.amt) > 0 else 0
        top_list.append({"code":pc,"name":tr.product_name,"qty":int(float(tr.qty)),
            "amt":float(tr.amt),"profit":float(tr.profit),"margin":pm,
            "stock_qty":stock_qty,"stock_amt":stock_amt,
            "daily_qty":float(tr.qty)/days_period,
            "stock_days":(stock_qty/(float(tr.qty)/days_period)) if float(tr.qty)>0 else 999})

    results[code] = {"name":stores_dq[code],"code":code,"sd":days_period,
        "ss":date_start,"se":date_end,
        "sq":tot_qty,"sa":tot_amt,"sp":tot_profit,"margin":margin,
        "isk":isk,"ia":inv_amt,"ar":ar,"zs":len(sold_codes),"zsa":0,
        "ssr":ssr,"neg":negc,
        "act_stocked":act_stocked,"act_total":len(act_codes),"act_coverage":act_cov,
        "gmroi":gmroi,"daily_sale":daily_sale,"avg_sku_amt":inv_amt/isk if isk>0 else 0,
        "top_list":top_list,"barcodes":barcodes,"sold_codes":sold_codes}

    print(f"  {results[code]['name'][:10]}: \u9500\u552e\u989d={tot_amt:.0f} SKU={isk} \u52a8\u9500\u7387={ar:.1f}% GMROI={gmroi:.3f}")

# \u8bc4\u5206
for code, r in results.items():
    r["score"] = min(r["gmroi"]/3,1)*40 + r["ar"]/100*25 + max(0,1-(r["ssr"]-0.5)/5)*20 + min(r["isk"]/800,1)*15

# \u6807\u6746
if bench_code in results:
    bench = results[bench_code]
    print(f"\u6807\u6746: {bench_code} {bench['name']} \u8bc4\u5206={bench['score']:.1f}")
    targets = {c: results[c] for c in results if c != bench_code}
else:
    sorted_codes = sorted(results.keys(), key=lambda c: results[c]["score"], reverse=True)
    bench_code = sorted_codes[0]
    bench = results[bench_code]
    targets = {c: results[c] for c in results if c != bench_code}
    print(f"\u6807\u6746(\u81ea\u52a8\u9009\u62e9): {bench_code} {bench['name']} \u8bc4\u5206={bench['score']:.1f}")

pickle.dump({"bench":bench,"targets":targets,"results":results,"stores":stores_dq,
    "inv_data":inv_data,"shelf_map":shelf_map,"prod_status":_prod_status,
    "prod_code_to_name":_prod_code_to_name,"prod_status_by_name":_prod_status_by_name,
    "store_callable":store_callable}, open(output_pkl,"wb"))
print(f"[{time.time()-t0:.1f}s] {output_pkl} \u5df2\u4fdd\u5b58")

# \u6e05\u7406\u4e34\u65f6\u6587\u4ef6
for tmpf in ["dq_codes.txt", "inv_temp.csv"]:
    if os.path.exists(tmpf):
        os.remove(tmpf)
        print(f"  \u6e05\u7406: {tmpf}")

print(f"\u5b8c\u6210. \u8017\u65f6: {time.time()-t0:.1f}s")
