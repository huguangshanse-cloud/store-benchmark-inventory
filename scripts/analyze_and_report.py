import psycopg2, pandas as pd, numpy as np, sys, os, pickle, argparse, json
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

def load_data(bench_code, target_codes, start_date, end_date, db_config, workdir):
    """Load sales from DB, inventory from Excel, and activity from DB."""
    os.chdir(workdir)
    conn = psycopg2.connect(**db_config)
    conn.set_client_encoding('UTF8')
    cur = conn.cursor()
    
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name")
    tables = [r[0] for r in cur.fetchall()]
    
    # Find sales tables covering the date range
    start_ym = start_date[:6]
    end_ym = end_date[:6]
    sales_tables = []
    for t in tables:
        if '销售清单-' in t and '同期' not in t:
            ym = t.split('-')[-1]
            if ym >= start_ym and ym <= end_ym:
                sales_tables.append(t)
    if not sales_tables:
        available = [t for t in tables if '销售清单-' in t and '同期' not in t]
        sales_tables = sorted(available)[-2:]
    
    print(f'Sales tables: {sales_tables}')
    
    # Get column names from first sales table
    cur.execute(f'SELECT * FROM "{sales_tables[0]}" LIMIT 0')
    scols = [d[0] for d in cur.description]
    s_org = [c for c in scols if '编码' in c and '组织' in c][0]
    s_prod = [c for c in scols if '编码' in c and '商品' in c][0]
    s_pname = [c for c in scols if '名称' in c and '商品' in c][0]
    s_qty = [c for c in scols if '数量' in c and '销售' in c][0]
    s_amt = [c for c in scols if '含税金额' in c and '销售' in c][0]
    s_profit = [c for c in scols if '含税毛利' in c][0] if any('含税毛利' in c for c in scols) else [c for c in scols if '毛利' in c][0]
    s_date = [c for c in scols if '营业日期' in c][0]
    
    # Query all stores
    all_codes = [bench_code] + target_codes
    all_sales = []
    for tbl in sales_tables:
        for code in all_codes:
            q = f'SELECT * FROM "{tbl}" WHERE "{s_org}" = %s'
            cur.execute(q, (code,))
            rows = cur.fetchall()
            df = pd.DataFrame(rows, columns=scols)
            all_sales.append(df)
    sales_df = pd.concat(all_sales, ignore_index=True) if all_sales else pd.DataFrame()
    if len(sales_df) > 0:
        sales_df[s_date] = pd.to_datetime(sales_df[s_date])
        if start_date:
            sales_df = sales_df[sales_df[s_date] >= pd.to_datetime(start_date)]
        if end_date:
            sales_df = sales_df[sales_df[s_date] <= pd.to_datetime(end_date)]
    
    # Inventory from Excel
    inv_files = [f for f in os.listdir('.') if '门店可用库存' in f and f.endswith('.xlsx')]
    if inv_files:
        inv_raw = pd.read_excel(inv_files[0])
        inv_raw['编码|组织'] = inv_raw['编码|组织'].astype(str)
        inv_raw['编码|商品'] = inv_raw['编码|商品'].astype(str)
    else:
        inv_raw = pd.DataFrame()
    
    # Activity from DB
    act_tables = [t for t in tables if '活动商品' in t]
    if act_tables:
        act_table = sorted(act_tables)[-1]
        cur.execute(f'SELECT * FROM "{act_table}"')
        act_rows = cur.fetchall()
        acols = [d[0] for d in cur.description]
        act_df = pd.DataFrame(act_rows, columns=acols)
    else:
        act_df = pd.DataFrame()
    
    cur.close(); conn.close()
    return sales_df, inv_raw, act_df, scols

def analyze_store(code, name, sales_df, inv_df, act_df, scols):
    s_org = [c for c in scols if '编码' in c and '组织' in c][0]
    s_prod = [c for c in scols if '编码' in c and '商品' in c][0]
    s_pname = [c for c in scols if '名称' in c and '商品' in c][0]
    s_qty = [c for c in scols if '数量' in c and '销售' in c][0]
    s_amt = [c for c in scols if '含税金额' in c and '销售' in c][0]
    s_profit = [c for c in scols if '含税毛利' in c][0] if any('含税毛利' in c for c in scols) else [c for c in scols if '毛利' in c][0]
    s_date = [c for c in scols if '营业日期' in c][0]
    
    s = sales_df[sales_df[s_org]==code].copy()
    if len(s)==0:
        return None
    
    sd = (s[s_date].max()-s[s_date].min()).days+1
    ss = s[s_date].min().strftime('%Y-%m-%d')
    se = s[s_date].max().strftime('%Y-%m-%d')
    sq = s[s_qty].sum()
    sa = s[s_amt].sum()
    sp = s[s_profit].sum()
    
    inv_store = inv_df[inv_df['编码|组织']==code] if len(inv_df)>0 else pd.DataFrame()
    isk = inv_store['编码|商品'].nunique() if len(inv_store)>0 else 0
    iq = inv_store['可用数量'].sum() if len(inv_store)>0 else 0
    ia = inv_store['库存含税金额'].sum() if len(inv_store)>0 else 0
    
    act_codes = set(act_df.iloc[:,2].astype(str).unique()) if len(act_df)>0 else set()
    inv_codes = set(inv_store['编码|商品'].unique()) if len(inv_store)>0 else set()
    ans = len([c for c in act_codes if c not in inv_codes]) if act_codes else 0
    
    sold_codes = set(s[s_prod].unique())
    ac = len(sold_codes & inv_codes) if inv_codes else 0
    zs = len(inv_codes - sold_codes)
    zsa = inv_store[~inv_store['编码|商品'].isin(sold_codes)]['库存含税金额'].sum() if len(inv_store)>0 else 0
    ar = ac/isk*100 if isk>0 else 0
    ssr = ia/sa if sa>0 else 999
    neg = len(inv_store[inv_store['可用数量']<0]) if len(inv_store)>0 else 0
    gmroi = sp/ia if ia>0 else 0
    
    return {
        'name':name,'code':code,'sd':sd,'ss':ss,'se':se,
        'sq':sq,'sa':sa,'sp':sp,'margin':sp/sa*100 if sa>0 else 0,
        'isk':isk,'iq':iq,'ia':ia,'ar':ar,'ac':ac,'zs':zs,'zsa':zsa,
        'ssr':ssr,'neg':neg,'ans':ans,'gmroi':gmroi,
        'daily_sale':sa/sd,'daily_qty':sq/sd,'avg_sku_amt':ia/isk if isk>0 else 0
    }

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--bench', required=True)
    ap.add_argument('--targets', required=True)
    ap.add_argument('--start', required=True)
    ap.add_argument('--end', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--workdir', default='.')
    args = ap.parse_args()
    
    db_config = {
        'host':'your_pg_host','port':5432,'database':'易服数据库',
        'user':'postgres','password':'your_password','connect_timeout':30
    }
    target_list = [c.strip() for c in args.targets.split(',')]
    
    print(f'Benchmark: {args.bench}, Targets: {target_list}')
    print(f'Period: {args.start} to {args.end}')
    
    sales_df, inv_df, act_df, scols = load_data(args.bench, target_list, args.start, args.end, db_config, args.workdir)
    
    analysis = {}
    analysis['bench'] = analyze_store(args.bench, f'标杆店({args.bench})', sales_df, inv_df, act_df, scols)
    for code in target_list:
        analysis[code] = analyze_store(code, f'目标店({code})', sales_df, inv_df, act_df, scols)
    
    print(f'Saving analysis to {args.out}')
    pickle.dump(analysis, open(args.out, 'wb'))
    print('Done.')
