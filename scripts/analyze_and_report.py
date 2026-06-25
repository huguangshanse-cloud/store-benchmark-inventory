import pymysql, pandas as pd, numpy as np, sys, os, pickle, argparse
from datetime import datetime
from decimal import Decimal

def get_db_config():
    return {
        'host': os.environ.get('ERP_DB_HOST', 'localhost'),
        'port': int(os.environ.get('ERP_DB_PORT', 3306)),
        'database': os.environ.get('ERP_DB_NAME', 'erpdata'),
        'user': os.environ.get('ERP_DB_USER', 'root'),
        'password': os.environ.get('ERP_DB_PASSWORD', ''),
        'connect_timeout': 120,
        'charset': 'utf8mb4'
    }

def load_data(bench_code, target_codes, start_date, end_date, workdir):
    os.chdir(workdir)
    cfg = get_db_config()
    conn = pymysql.connect(**cfg)
    cur = conn.cursor()
    
    all_codes = [bench_code] + target_codes
    placeholders = ','.join(['%s'] * len(all_codes))
    q = f'''SELECT org_code, org_name, product_code, product_name,
            sales_quantity, tax_included_sales_amount,
            tax_included_profit_amount, report_date
            FROM yf_product_sales_detail
            WHERE org_code IN ({placeholders})
            AND report_date BETWEEN %s AND %s'''
    cur.execute(q, all_codes + [start_date, end_date])
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    sales_df = pd.DataFrame(rows, columns=cols)
    if len(sales_df) > 0:
        sales_df['report_date'] = pd.to_datetime(sales_df['report_date'])
    cur.close()
    conn.close()
    
    # Inventory from Excel
    inv_files = [f for f in os.listdir(workdir) if '门店可用库存查询-导出' in f and f.endswith('.xlsx')]
    inv_raw = pd.read_excel(os.path.join(workdir, sorted(inv_files)[-1])) if inv_files else pd.DataFrame()
    if len(inv_raw) > 0:
        inv_raw['编码|组织'] = inv_raw['编码|组织'].astype(str)
        inv_raw['编码|商品'] = inv_raw['编码|商品'].astype(str)
    
    # Activity from Excel (fallback to DB)
    act_files = [f for f in os.listdir(workdir) if '活动商品' in f and f.endswith('.xlsx')]
    if act_files:
        act_df = pd.read_excel(os.path.join(workdir, act_files[0]), header=None, skiprows=1)
        act_df.columns = ['at','cat','pcode','pname','spec','rp','mp','ap','rr','br','dr','st','ss','pt','rt']
        act_df = act_df[act_df['pcode']!='易服码'].copy()
    else:
        act_df = pd.DataFrame()
    
    return sales_df, inv_raw, act_df

def analyze_store(code, name, sales_df, inv_df, act_df, start_date, end_date):
    s = sales_df[sales_df['org_code']==code].copy()
    j = inv_df[inv_df['编码|组织']==code].copy() if len(inv_df)>0 else pd.DataFrame()
    if len(s)==0: return None
    
    for col in ['sales_quantity','tax_included_sales_amount','tax_included_profit_amount']:
        if col in s.columns:
            s[col] = s[col].apply(lambda x: float(x) if isinstance(x, Decimal) else x)
    
    sd = (s['report_date'].max()-s['report_date'].min()).days+1
    ss = s['report_date'].min().strftime('%Y-%m-%d')
    se = s['report_date'].max().strftime('%Y-%m-%d')
    sq = s['sales_quantity'].sum()
    sa = s['tax_included_sales_amount'].sum()
    sp = s['tax_included_profit_amount'].sum()
    
    isk = j['编码|商品'].nunique() if len(j)>0 else 0
    iq = j['可用数量'].sum() if len(j)>0 else 0
    ia = j['库存含税金额'].sum() if len(j)>0 else 0
    
    sold = set(s['product_code'].unique())
    jc = set(j['编码|商品'].unique()) if len(j)>0 else set()
    ac = len(sold & jc)
    zs = len(jc - sold)
    zsa = j[~j['编码|商品'].isin(sold)]['库存含税金额'].sum() if len(j)>0 else 0
    ar = ac/isk*100 if isk>0 else 0
    ssr = ia/sa if sa>0 else 999
    neg = len(j[j['可用数量']<0]) if len(j)>0 else 0
    gmroi = sp/ia if ia>0 else 0
    
    act_codes_set = set(act_df['pcode'].astype(str).unique()) if len(act_df)>0 else set()
    ans = len([c for c in act_codes_set if c not in jc or
               (len(j)>0 and j[j['编码|商品']==c]['可用数量'].sum()<=0)])
    
    ts = s.groupby(['product_code','product_name']).agg(
        sq2=('sales_quantity','sum'),
        sa2=('tax_included_sales_amount','sum'),
        sp2=('tax_included_profit_amount','sum')
    ).sort_values('sa2', ascending=False).head(50)
    
    top_list = []
    for idx, row in ts.iterrows():
        code_p = idx[0]
        inv_row = j[j['编码|商品']==code_p] if len(j)>0 else pd.DataFrame()
        stock_q = inv_row['可用数量'].sum() if len(inv_row)>0 else 0
        stock_a = inv_row['库存含税金额'].sum() if len(inv_row)>0 else 0
        top_list.append({
            'code': code_p, 'name': idx[1],
            'qty': int(row['sq2']), 'amt': float(row['sa2']),
            'profit': float(row['sp2']),
            'margin': float(row['sp2']/row['sa2']*100) if row['sa2']>0 else 0,
            'stock_qty': float(stock_q), 'stock_amt': float(stock_a),
            'daily_qty': row['sq2']/sd,
            'stock_days': float(stock_q)/(row['sq2']/sd) if row['sq2']>0 else 999
        })
    
    return {
        'name': name, 'code': code, 'sd': sd, 'ss': ss, 'se': se,
        'sq': sq, 'sa': sa, 'sp': sp,
        'margin': sp/sa*100 if sa>0 else 0,
        'isk': isk, 'iq': iq, 'ia': ia,
        'ar': ar, 'ac': ac, 'zs': zs, 'zsa': zsa,
        'ssr': ssr, 'neg': neg, 'ans': ans, 'gmroi': gmroi,
        'daily_sale': sa/sd, 'daily_qty': sq/sd,
        'avg_sku_amt': ia/isk if isk>0 else 0,
        'top_list': top_list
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
    
    target_list = [c.strip() for c in args.targets.split(',')]
    print(f'Bench: {args.bench}, Targets: {len(target_list)}, Period: {args.start}~{args.end}')
    
    sales_df, inv_df, act_df = load_data(args.bench, target_list, args.start, args.end, args.workdir)
    
    # Get store names
    names = {}
    all_codes = [args.bench] + target_list
    for code in all_codes:
        s = sales_df[sales_df['org_code']==code]
        names[code] = s['org_name'].iloc[0] if len(s)>0 else f'Store_{code}'
    
    analysis = {}
    analysis['bench'] = analyze_store(args.bench, names[args.bench], sales_df, inv_df, act_df, args.start, args.end)
    for code in target_list:
        analysis[code] = analyze_store(code, names.get(code, f'Store_{code}'), sales_df, inv_df, act_df, args.start, args.end)
    
    pickle.dump({'bench': analysis['bench'], 'targets': {k:v for k,v in analysis.items() if k != 'bench'}, 'stores': names}, open(args.out, 'wb'))
    valid = sum(1 for v in analysis.values() if v is not None)
    print(f'Done: {valid} stores analyzed, saved to {args.out}')
