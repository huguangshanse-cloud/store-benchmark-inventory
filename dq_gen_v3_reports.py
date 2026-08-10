# -*- coding: utf-8 -*-
"""湖州德清片区逐店易捷便利店商品经营分析报告生成器。

数据来源：dq_full_data_v2.pkl（销售、库存、活动、可叫货、保质期中间数据）。
报告按用户确认的 5 大部分模板输出，能力缺口统一标注“待开发”。
"""

import argparse
import json
import os
import pickle
import time
from collections import Counter

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


BASE = os.path.dirname(os.path.abspath(__file__))
PERIOD_START = "2026-07-01"
PERIOD_END = "2026-07-31"
DAYS = 31
INV_SNAPSHOT = "2026-08-01"
DISTRICT = "杭州上城片区"

TA_KEYWORDS = [
    "烟",
    "利群",
    "云烟",
    "黄鹤楼",
    "芙蓉王",
    "泰山",
    "红塔山",
    "南京",
    "黄金叶",
    "玉溪",
    "白沙",
    "贵烟",
    "七匹狼",
    "双喜",
    "娇子",
    "好猫",
    "长白山",
    "金圣",
    "真龙",
    "冬虫夏草",
    "黄山",
    "酒",
    "五粮液",
    "茅台",
    "泸州老窖",
    "洋河",
    "剑南春",
    "古井",
    "习酒",
    "郎酒",
    "水井坊",
    "舍得",
    "汾酒",
    "牛栏山",
    "红星",
    "青岛",
    "雪花",
    "百威",
    "RIO",
    "劲酒",
    "张裕",
    "长城",
    "锐澳",
    "马爹利",
    "轩尼诗",
    "人头马",
    "荞华士",
    "江小白",
    "古越龙山",
    "会稽山",
]


def norm_code(value):
    """统一商品编码为 5 位字符串，原值超过 5 位保持不变。"""
    text = str(value).strip()
    return text.zfill(5) if text else ""


def fmt_money(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "待开发"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "待开发"
    if abs(value) >= 10000:
        return f"{value / 10000:.1f}万"
    return f"{value:,.0f}"


def fmt_num(value, digits=0):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "待开发"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "待开发"
    return f"{value:,.{digits}f}"


def is_ta_product(name, cat_big_code, cat_mid_name):
    text = f"{name} {cat_mid_name}"
    if str(cat_big_code) in ("20", "21"):
        return True
    return any(keyword in text for keyword in TA_KEYWORDS)


def load_pkl(path):
    with open(path, "rb") as fh:
        return pickle.load(fh)


def build_inv_agg(inv_df):
    if inv_df is None or len(inv_df) == 0:
        return pd.DataFrame(
            columns=[
                "sku",
                "qty",
                "amt",
                "cat_code",
                "cat_name",
                "spec",
                "name",
            ]
        )
    inv = inv_df.copy()
    inv["sku"] = inv.iloc[:, 4].astype(str).map(norm_code)
    agg = (
        inv.groupby("sku", as_index=False)
        .agg(
            qty=("col_7", "sum"),
            amt=("col_8", "sum"),
            cat_code=("col_2", "first"),
            cat_name=("col_3", "first"),
            spec=("col_6", "first"),
            name=("col_5", "first"),
        )
    )
    return agg


def build_sale_agg(sp_df):
    cols = [
        "sku",
        "name",
        "barcode",
        "spec",
        "cat_big_code",
        "cat_big_name",
        "cat_mid_code",
        "cat_mid_name",
        "qty",
        "amt",
        "profit",
        "daily_qty",
        "daily_amt",
    ]
    if sp_df is None or len(sp_df) == 0:
        return pd.DataFrame(columns=cols)
    sp = sp_df.copy()
    sp["sku"] = sp["product_code"].astype(str).map(norm_code)
    agg = (
        sp.groupby("sku", as_index=False)
        .agg(
            name=("product_name", "first"),
            barcode=("product_barcode", "first"),
            spec=("product_spec", "first"),
            cat_big_code=("category_big_code", "first"),
            cat_big_name=("category_big_name", "first"),
            cat_mid_code=("category_mid_code", "first"),
            cat_mid_name=("category_mid_name", "first"),
            qty=("qty", "sum"),
            amt=("amt", "sum"),
            profit=("profit", "sum"),
        )
        .reset_index(drop=True)
    )
    agg["daily_qty"] = agg["qty"] / DAYS
    agg["daily_amt"] = agg["amt"] / DAYS
    return agg[cols]


def safe_sort(df, by, ascending=True):
    if df is None or len(df) == 0:
        return df
    return df.sort_values(by, ascending=ascending)


def load_callable(path):
    df = pd.read_excel(path)
    if len(df) == 0:
        return pd.DataFrame(columns=["sku", "name", "status", "category"])
    return pd.DataFrame(
        {
            "sku": df.iloc[:, 0].astype(str).map(norm_code),
            "name": df.iloc[:, 1].astype(str).str.strip(),
            "status": df.iloc[:, 2].astype(str).str.strip(),
            "category": df.iloc[:, 3].astype(str).str.strip(),
        }
    )


def build_store(data, code, callable_df=None):
    name = data["stores"].get(code, "")
    inv_df = data["inv_data"].get(code)
    sp_df = data["store_products"].get(code)

    inv_agg = build_inv_agg(inv_df)
    sale_agg = build_sale_agg(sp_df)

    stock_skus = set(inv_agg["sku"].tolist()) if len(inv_agg) else set()
    sold_skus = set(sale_agg["sku"].tolist()) if len(sale_agg) else set()
    sale_by_sku = sale_agg.set_index("sku").to_dict("index") if len(sale_agg) else {}
    inv_by_sku = inv_agg.set_index("sku").to_dict("index") if len(inv_agg) else {}

    total_sku = len(stock_skus)
    inv_amt = float(inv_agg["amt"].sum()) if len(inv_agg) else 0.0
    sale_amt = float(sale_agg["amt"].sum()) if len(sale_agg) else 0.0
    sale_qty = float(sale_agg["qty"].sum()) if len(sale_agg) else 0.0
    sale_profit = float(sale_agg["profit"].sum()) if len(sale_agg) else 0.0
    margin = sale_profit / sale_amt * 100 if sale_amt > 0 else 0.0
    daily_sale = sale_amt / DAYS if sale_amt > 0 else 0.0

    sold_with_stock = stock_skus & sold_skus
    ar = len(sold_with_stock) / total_sku * 100 if total_sku else 0.0
    zero_skus = {
        sku for sku in stock_skus if inv_by_sku[sku]["qty"] > 0 and sku not in sold_skus
    }
    zero_df = inv_agg[inv_agg["sku"].isin(zero_skus)].sort_values(
        "amt", ascending=False
    )
    zero_amt = float(zero_df["amt"].sum()) if len(zero_df) else 0.0

    neg_df = inv_agg[inv_agg["qty"] < 0].sort_values("amt", ascending=True)
    neg_sku = len(neg_df)
    neg_amt = float(neg_df["amt"].sum()) if len(neg_df) else 0.0
    neg_cat_counter = Counter(neg_df["cat_name"].astype(str)) if len(neg_df) else Counter()
    neg_main_cats = "、".join(
        f"{cat}({count})" for cat, count in neg_cat_counter.most_common(3)
    )

    slow_rows = []
    for sku in stock_skus:
        if inv_by_sku[sku]["qty"] <= 0:
            continue
        sr = sale_by_sku.get(sku)
        if not sr or sr.get("daily_qty", 0) <= 0:
            continue
        turnover_days = float(inv_by_sku[sku]["qty"]) / float(sr["daily_qty"])
        if turnover_days > 100:
            grade = "A" if turnover_days > 200 else "B"
            slow_rows.append(
                {
                    "sku": sku,
                    "name": inv_by_sku[sku]["name"],
                    "spec": inv_by_sku[sku]["spec"],
                    "cat_name": inv_by_sku[sku]["cat_name"],
                    "qty": inv_by_sku[sku]["qty"],
                    "amt": inv_by_sku[sku]["amt"],
                    "turnover_days": turnover_days,
                    "grade": grade,
                }
            )
    slow_df = safe_sort(pd.DataFrame(slow_rows), "amt", ascending=False)
    slow_skus = set(slow_df["sku"].tolist()) if len(slow_df) else set()
    slow_sku_count = len(slow_df)
    slow_amt = float(slow_df["amt"].sum()) if len(slow_df) else 0.0
    slow_a = int((slow_df["grade"] == "A").sum()) if len(slow_df) else 0
    slow_b = slow_sku_count - slow_a

    # 保质期映射：销售条码 + 商品主档条码
    shelf_map = data.get("shelf_map", {})
    prod_meta = data.get("prod_meta", {})
    shelf_by_sku = {}
    if len(sale_agg):
        for _, row in sale_agg.iterrows():
            bc = str(row.get("barcode") or "")
            if bc and bc in shelf_map:
                shelf_by_sku[row["sku"]] = int(shelf_map[bc])
    for raw_code, meta in prod_meta.items():
        bc = str(meta.get("barcode") or "")
        if bc and bc in shelf_map:
            shelf_by_sku[norm_code(raw_code)] = int(shelf_map[bc])

    expiry_rows = []
    expiry_nosale_shelf = 0
    for sku in stock_skus:
        if inv_by_sku[sku]["qty"] <= 0:
            continue
        shelf_days = shelf_by_sku.get(sku)
        sr = sale_by_sku.get(sku)
        if not shelf_days:
            continue
        if sku in zero_skus:
            expiry_nosale_shelf += 1
        if not sr or sr.get("daily_qty", 0) <= 0:
            continue
        turnover_days = float(inv_by_sku[sku]["qty"]) / float(sr["daily_qty"])
        if turnover_days >= shelf_days * 0.8:
            status = "临期" if turnover_days >= shelf_days else "关注"
            if turnover_days >= shelf_days:
                remain = f"超{int(turnover_days - shelf_days)}天"
            else:
                remain = f"剩{int(shelf_days - turnover_days)}天"
            expiry_rows.append(
                {
                    "sku": sku,
                    "name": inv_by_sku[sku]["name"],
                    "spec": inv_by_sku[sku]["spec"],
                    "cat_name": inv_by_sku[sku]["cat_name"],
                    "qty": inv_by_sku[sku]["qty"],
                    "amt": inv_by_sku[sku]["amt"],
                    "daily_qty": sr["daily_qty"],
                    "turnover_days": turnover_days,
                    "shelf_days": shelf_days,
                    "remain": remain,
                    "status": status,
                }
            )
    expiry_df = safe_sort(pd.DataFrame(expiry_rows), "amt", ascending=False)
    expiry_count = len(expiry_df)
    expiry_amt = float(expiry_df["amt"].sum()) if len(expiry_df) else 0.0

    # 活动商品缺货
    act_meta = data.get("act_meta") or {}
    act_items = []
    if act_meta:
        for raw_code, meta in act_meta.items():
            act_items.append(
                {
                    "sku": norm_code(raw_code),
                    "form": str(meta.get("activity_form") or "未分组"),
                    "name": str(meta.get("product_name") or ""),
                }
            )
    else:
        for raw_code in data.get("act_codes", []):
            act_items.append({"sku": norm_code(raw_code), "form": "未分组", "name": ""})
    act_df = pd.DataFrame(act_items).drop_duplicates("sku")
    act_total = len(act_df)
    act_stock_skus = {
        sku for sku in stock_skus if inv_by_sku[sku]["qty"] > 0
    } if stock_skus else set()
    if len(act_df):
        act_df["stocked"] = act_df["sku"].isin(act_stock_skus)
        act_missing_df = act_df[~act_df["stocked"]].copy()
    else:
        act_missing_df = pd.DataFrame(
            columns=["sku", "form", "name", "stocked"]
        )
    act_stocked = act_total - len(act_missing_df)
    act_missing_rate = len(act_missing_df) / act_total * 100 if act_total else 0.0
    act_form_rows = []
    if len(act_df):
        for form, g in act_df.groupby("form"):
            total = len(g)
            stocked = int(g["stocked"].sum())
            act_form_rows.append(
                {
                    "form": form,
                    "total": total,
                    "stocked": stocked,
                    "missing": total - stocked,
                    "missing_rate": (total - stocked) / total * 100 if total else 0,
                }
            )
    act_form_df = pd.DataFrame(act_form_rows)

    # 可叫货状态
    prod_status = data.get("prod_status", {})
    prod_meta_norm = {
        norm_code(code): meta for code, meta in data.get("prod_meta", {}).items()
    }
    callable_status = {}
    callable_name = {}
    callable_cat = {}
    if callable_df is not None and len(callable_df):
        clean = callable_df.drop_duplicates("sku")
        callable_status = dict(zip(clean["sku"], clean["status"]))
        callable_name = dict(zip(clean["sku"], clean["name"]))
        callable_cat = dict(zip(clean["sku"], clean["category"]))
        prov_callable_entries = len(callable_df)
        prov_callable_unique = len(clean)
    else:
        callable_status = {
            norm_code(code): status
            for code, status in prod_status.items()
            if str(status) not in ("", "商品状态", "unknown")
        }
        prov_callable_entries = len(callable_status)
        prov_callable_unique = len(callable_status)

    callable_skus = stock_skus & set(callable_status)
    callable_count = len(callable_skus)
    callable_rate = callable_count / total_sku * 100 if total_sku else 0.0
    prov_callable_rate = (
        callable_count / prov_callable_unique * 100 if prov_callable_unique else 0.0
    )
    status_rows = []
    for status in ["正常", "新品", "淘汰", "清库", "暂停"]:
        skus = {sku for sku in callable_skus if callable_status[sku] == status}
        sub = inv_agg[inv_agg["sku"].isin(skus)] if skus else pd.DataFrame()
        status_rows.append(
            {
                "status": status,
                "count": len(skus),
                "amt": float(sub["amt"].sum()) if len(sub) else 0.0,
                "slow_count": len(skus & slow_skus),
            }
        )
    status_df = pd.DataFrame(status_rows)

    def callable_item_frame(skus):
        rows = []
        for sku in sorted(skus):
            ir = inv_by_sku.get(sku, {})
            pm = prod_meta_norm.get(sku, {})
            rows.append(
                {
                    "sku": sku,
                    "name": ir.get("name") or callable_name.get(sku, ""),
                    "spec": ir.get("spec") or pm.get("spec", ""),
                    "cat_name": ir.get("cat_name") or callable_cat.get(sku, ""),
                    "status": callable_status.get(sku, ""),
                    "qty": ir.get("qty", 0) if ir else 0,
                    "amt": ir.get("amt", 0) if ir else 0,
                }
            )
        return pd.DataFrame(rows)

    new_all = {
        sku for sku, status in callable_status.items() if status == "新品"
    }
    new_missing_df = safe_sort(
        callable_item_frame(new_all - stock_skus), "amt", ascending=False
    )
    new_stock_df = safe_sort(
        callable_item_frame(new_all & stock_skus), "amt", ascending=False
    )
    status_clean_df = {}
    for status in ["淘汰", "清库", "暂停"]:
        skus = {
            sku for sku, item_status in callable_status.items() if item_status == status
        }
        status_clean_df[status] = safe_sort(
            callable_item_frame(skus & stock_skus), "amt", ascending=False
        )

    # 库存结构
    cat_rows = []
    if len(inv_agg):
        for (cat_code, cat_name), g in inv_agg.groupby(
            ["cat_code", "cat_name"], dropna=False
        ):
            skus = set(g["sku"])
            sg = sale_agg[sale_agg["sku"].isin(skus)] if len(sale_agg) else pd.DataFrame()
            sold_in_cat = set(sg["sku"].tolist()) if len(sg) else set()
            cat_sale_amt = float(sg["amt"].sum()) if len(sg) else 0.0
            cat_profit = float(sg["profit"].sum()) if len(sg) else 0.0
            cat_inv_amt = float(g["amt"].sum())
            daily_cat_sale = cat_sale_amt / DAYS
            cat_rows.append(
                {
                    "cat_code": cat_code,
                    "cat_name": cat_name,
                    "sku": len(skus),
                    "inv_amt": cat_inv_amt,
                    "sale_amt": cat_sale_amt,
                    "profit": cat_profit,
                    "ar": len(sold_in_cat) / len(skus) * 100 if skus else 0,
                    "ssr": cat_inv_amt / daily_cat_sale
                    if daily_cat_sale > 0
                    else None,
                    "gmroi": cat_profit / cat_inv_amt if cat_inv_amt else 0,
                    "role": "待开发",
                }
            )
    cat_struct = safe_sort(pd.DataFrame(cat_rows), "inv_amt", ascending=False)

    # 销售排名（剔除烟酒）
    sales_top = pd.DataFrame()
    if len(sale_agg):
        non_ta = sale_agg[
            ~sale_agg.apply(
                lambda r: is_ta_product(
                    str(r["name"]), str(r["cat_big_code"]), str(r["cat_mid_name"])
                ),
                axis=1,
            )
        ].copy()
        non_ta = non_ta.sort_values("amt", ascending=False).head(50)
        rows = []
        for _, r in non_ta.iterrows():
            stock_qty = float(inv_by_sku[r["sku"]]["qty"]) if r["sku"] in inv_by_sku else 0.0
            stock_days = (
                stock_qty / float(r["daily_qty"]) if float(r["daily_qty"]) > 0 else 0.0
            )
            if stock_days < 0:
                risk = "库存异常"
            elif stock_days == 0:
                risk = "高"
            elif stock_days < 7:
                risk = "高"
            elif stock_days < 14:
                risk = "中"
            elif stock_days < 30:
                risk = "低"
            else:
                risk = "充足"
            rows.append(
                {
                    "sku": r["sku"],
                    "name": r["name"],
                    "cat_big_name": r["cat_big_name"],
                    "cat_mid_name": r["cat_mid_name"],
                    "spec": r["spec"],
                    "qty": r["qty"],
                    "amt": r["amt"],
                    "profit": r["profit"],
                    "margin": r["profit"] / r["amt"] * 100 if r["amt"] else 0,
                    "stock_qty": stock_qty,
                    "stock_days": stock_days,
                    "risk": risk,
                }
            )
        sales_top = pd.DataFrame(rows)

    ssr = inv_amt / daily_sale if daily_sale > 0 else None
    gmroi = sale_profit / inv_amt if inv_amt > 0 else 0.0
    ssr_score = max(ssr, 0) if ssr is not None else 0
    score = (
        min(max(gmroi, 0) / 3, 1) * 40
        + min(ar, 100) / 100 * 25
        + max(0, 1 - (ssr_score - 0.5) / 5) * 20
        + min(total_sku / 800, 1) * 15
    )
    score = max(0.0, min(100.0, score))
    grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 55 else "D"

    metrics = {
        "name": name,
        "code": code,
        "has_sales": bool(len(sale_agg) > 0),
        "sa": sale_amt,
        "sq": sale_qty,
        "sp": sale_profit,
        "margin": margin,
        "daily_sale": daily_sale,
        "total_sku": total_sku,
        "inv_amt": inv_amt,
        "ar": ar,
        "zs": len(sold_skus),
        "zsa": len(zero_skus),
        "zero_amt": zero_amt,
        "ssr": ssr,
        "gmroi": gmroi,
        "avg_sku_amt": inv_amt / total_sku if total_sku else 0.0,
        "neg_sku": neg_sku,
        "neg_amt": neg_amt,
        "neg_main_cats": neg_main_cats or "无",
        "slow_sku": slow_sku_count,
        "slow_a": slow_a,
        "slow_b": slow_b,
        "slow_amt": slow_amt,
        "expiry_sku": expiry_count,
        "expiry_amt": expiry_amt,
        "expiry_nosale": expiry_nosale_shelf,
        "act_total": act_total,
        "act_stocked": act_stocked,
        "act_missing": len(act_missing_df),
        "act_missing_rate": act_missing_rate,
        "callable_sku": callable_count,
        "callable_rate": callable_rate,
        "prov_callable_rate": prov_callable_rate,
        "prov_callable_entries": prov_callable_entries,
        "prov_callable_unique": prov_callable_unique,
        "score": score,
        "grade": grade,
    }

    return {
        "code": code,
        "name": name,
        "metrics": metrics,
        "inv_agg": inv_agg,
        "sale_agg": sale_agg,
        "sale_by_sku": sale_by_sku,
        "inv_by_sku": inv_by_sku,
        "stock_skus": stock_skus,
        "sold_skus": sold_skus,
        "zero_df": zero_df,
        "neg_df": neg_df,
        "slow_df": slow_df,
        "slow_skus": slow_skus,
        "expiry_df": expiry_df,
        "act_missing_df": act_missing_df,
        "act_form_df": act_form_df,
        "status_df": status_df,
        "new_missing_df": new_missing_df,
        "new_stock_df": new_stock_df,
        "status_clean_df": status_clean_df,
        "cat_struct": cat_struct,
        "sales_top": sales_top,
    }


def build_core_products(bench_store):
    """标杆门店 2/8 核心商品：剔除烟酒后按销售金额累计 80% 截断。"""
    sale = bench_store["sale_agg"]
    if len(sale) == 0:
        return pd.DataFrame()
    non_ta = sale[
        ~sale.apply(
            lambda r: is_ta_product(
                str(r["name"]), str(r["cat_big_code"]), str(r["cat_mid_name"])
            ),
            axis=1,
        )
    ].sort_values("amt", ascending=False)
    total = float(non_ta["amt"].sum())
    rows = []
    cum = 0.0
    for _, r in non_ta.iterrows():
        cum += float(r["amt"])
        rows.append(
            {
                "sku": r["sku"],
                "name": r["name"],
                "cat_big_name": r["cat_big_name"],
                "cat_mid_name": r["cat_mid_name"],
                "spec": r["spec"],
                "bench_amt": float(r["amt"]),
                "bench_qty": float(r["qty"]),
                "cum_pct": cum / total if total else 0,
            }
        )
        if cum >= total * 0.8:
            break
    return pd.DataFrame(rows)


def median_metrics(store_map):
    rows = [s["metrics"] for s in store_map.values() if s["metrics"]["has_sales"]]
    if not rows:
        return {}
    keys = [
        "score",
        "sa",
        "margin",
        "gmroi",
        "ar",
        "ssr",
        "total_sku",
        "inv_amt",
        "daily_sale",
        "neg_sku",
        "zsa",
        "slow_sku",
        "act_missing_rate",
        "callable_rate",
    ]
    med = {}
    for key in keys:
        values = [r.get(key) for r in rows]
        values = [v for v in values if v is not None and pd.notna(v)]
        med[key] = float(pd.Series(values).median()) if values else None
    return med


def load_styles():
    tpl_path = os.path.join(BASE, "dq_template.json")
    with open(tpl_path, "r", encoding="utf-8") as fh:
        tpl = json.load(fh)
    st = tpl["styles"]

    def make(name, font, size, leading, bold, align, after):
        return ParagraphStyle(
            name=name,
            fontName=font,
            fontSize=size,
            leading=leading,
            bold=bold,
            alignment=align,
            spaceAfter=after,
            wordWrap="CJK",
        )

    styles = {
        "h1": make(
            "H1", st["h1"]["font"], st["h1"]["size"], st["h1"]["leading"],
            st["h1"]["bold"], TA_CENTER, st["h1"]["sa"] * mm,
        ),
        "h2": make(
            "H2", st["h2"]["font"], st["h2"]["size"], st["h2"]["leading"],
            st["h2"]["bold"], TA_LEFT, st["h2"]["sa"] * mm,
        ),
        "h3": make(
            "H3", st["h3"]["font"], st["h3"]["size"], st["h3"]["leading"],
            st["h3"]["bold"], TA_LEFT, st["h3"]["sa"] * mm,
        ),
        "bd": make(
            "BD", st["bd"]["font"], st["bd"]["size"], st["bd"]["leading"],
            st["bd"]["bold"], TA_LEFT, st["bd"]["sa"] * mm,
        ),
        "th": make(
            "TH", st["th"]["font"], st["th"]["size"], st["th"]["leading"],
            st["th"]["bold"], TA_CENTER, 0,
        ),
        "td": make(
            "TD", st["td"]["font"], st["td"]["size"], st["td"]["leading"],
            st["td"]["bold"], TA_CENTER, 0,
        ),
        "br": make(
            "BR", st["br"]["font"], st["br"]["size"], st["br"]["leading"],
            st["br"]["bold"], TA_LEFT, st["br"]["sa"] * mm,
        ),
    }
    return styles


def build_table(headers, rows, widths_mm):
    data = [[Paragraph(str(h), styles["th"]) for h in headers]]
    for row in rows:
        data.append([Paragraph("" if c is None else str(c), styles["td"]) for c in row])
    table = Table(data, colWidths=[w * mm for w in widths_mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.85, 0.85, 0.90)),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.7, 0.7, 0.7)),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.Color(1, 1, 1), colors.Color(0.95, 0.95, 0.97)],
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return table


styles = {}


def generate_pdf(store, bench_store, core_df, medians, outdir):
    m = store["metrics"]
    bm = bench_store["metrics"]
    code = store["code"]
    name = m["name"]
    grade = m["grade"]
    bench_grade = bm["grade"]

    def fmt_metric(value):
        return "待开发" if value is None else f"{float(value):.2f}"

    fn = os.path.join(
        outdir, f"易捷便利店商品经营分析报告_{code}_{name.replace(' ', '')}.pdf"
    )
    doc = SimpleDocTemplate(
        fn,
        pagesize=A4,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        leftMargin=13 * mm,
        rightMargin=13 * mm,
    )
    story = []

    story.append(Paragraph("易捷便利店商品经营分析报告", styles["h1"]))
    story.append(Paragraph(f"门店：{name}（{code}）", styles["bd"]))
    story.append(Paragraph(f"片区：{DISTRICT}", styles["bd"]))
    story.append(Paragraph(f"分析期间：{PERIOD_START} 至 {PERIOD_END}", styles["bd"]))
    story.append(Paragraph(f"库存快照：{INV_SNAPSHOT}", styles["bd"]))
    story.append(
        Paragraph(
            f"标杆门店：{bm['name']}（{bench_store['code']}）",
            styles["bd"],
        )
    )
    story.append(Paragraph("数据口径：销售为含税销售明细，库存为可用库存含税金额；周转天数=库存数量÷日均销量；SSR=库存金额÷日均销售额；GMROI=毛利额÷库存金额。", styles["bd"]))
    story.append(Paragraph("能力缺口说明：全省销售聚合、品类角色、环比趋势、责任人/完成时限等数据暂缺，相关指标标注为“待开发”。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))

    # 一、今日必办
    story.append(Paragraph("一、今日必办", styles["h2"]))
    story.append(Paragraph("1.1 负库存商品", styles["h3"]))
    story.append(
        build_table(
            ["指标", "数值", "说明"],
            [
                ["负库存SKU数", fmt_num(m["neg_sku"]), "可用数量小于0的商品"],
                ["涉及金额", fmt_money(m["neg_amt"]), "库存含税金额合计"],
                ["主要大类", m["neg_main_cats"], "按负库存SKU数量统计"],
                ["可能原因", "待开发", "需硬编码规则或人工核查"],
            ],
            [32, 42, 70],
        )
    )
    story.append(Spacer(1, 2 * mm))
    neg = store["neg_df"].head(15)
    if len(neg):
        story.append(
            build_table(
                ["商品", "规格", "大类", "可用数量", "库存金额", "可能原因"],
                [
                    [
                        r["name"],
                        r["spec"],
                        r["cat_name"],
                        fmt_num(r["qty"]),
                        fmt_money(r["amt"]),
                        "待开发",
                    ]
                    for _, r in neg.iterrows()
                ],
                [40, 18, 24, 18, 22, 22],
            )
        )
    else:
        story.append(Paragraph("无负库存商品。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("1.2 临期商品", styles["h3"]))
    story.append(
        build_table(
            ["指标", "数值", "说明"],
            [
                ["临期/关注SKU数", fmt_num(m["expiry_sku"]), "周转天数≥保质期80%"],
                ["涉及金额", fmt_money(m["expiry_amt"]), "库存含税金额合计"],
                ["无销售需人工核查", fmt_num(m["expiry_nosale"]), "有保质期但本期无销售"],
            ],
            [38, 28, 78],
        )
    )
    story.append(Spacer(1, 2 * mm))
    expiry = store["expiry_df"].head(15)
    if len(expiry):
        story.append(
            build_table(
                ["商品", "规格", "大类", "库存数量", "周转天数", "保质期(天)", "状态"],
                [
                    [
                        r["name"],
                        r["spec"],
                        r["cat_name"],
                        fmt_num(r["qty"]),
                        f"{r['turnover_days']:.0f}",
                        fmt_num(r["shelf_days"]),
                        f"{r['remain']} {r['status']}",
                    ]
                    for _, r in expiry.iterrows()
                ],
                [38, 16, 20, 16, 18, 18, 26],
            )
        )
    else:
        story.append(Paragraph("无临期商品。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("1.3 活动商品缺货预警", styles["h3"]))
    story.append(
        build_table(
            ["指标", "数值", "说明"],
            [
                ["活动商品总数", fmt_num(m["act_total"]), "按商品编码去重"],
                ["本店有货", fmt_num(m["act_stocked"]), "可用数量>0"],
                ["缺货SKU数", fmt_num(m["act_missing"]), "本期库存快照无货"],
                ["缺货率", f"{m['act_missing_rate']:.1f}%", "缺货SKU÷活动商品总数"],
                ["全省活动店均销量", "待开发", "需全省销售聚合"],
                ["预估损失", "待开发", "需全省销售聚合"],
                ["建议补货量", "待开发", "需全省销售聚合"],
            ],
            [38, 28, 78],
        )
    )
    story.append(Spacer(1, 2 * mm))
    act_form = store["act_form_df"]
    if len(act_form):
        story.append(
            build_table(
                ["活动形式", "活动SKU数", "有货", "缺货", "缺货率"],
                [
                    [
                        r["form"],
                        fmt_num(r["total"]),
                        fmt_num(r["stocked"]),
                        fmt_num(r["missing"]),
                        f"{r['missing_rate']:.1f}%",
                    ]
                    for _, r in act_form.iterrows()
                ],
                [52, 28, 28, 28, 28],
            )
        )
        story.append(Spacer(1, 2 * mm))
    missing_act = store["act_missing_df"].head(10)
    if len(missing_act):
        story.append(
            build_table(
                ["活动形式", "编码", "商品名称", "状态"],
                [
                    [r["form"], r["sku"], r["name"], "缺货"]
                    for _, r in missing_act.iterrows()
                ],
                [48, 20, 76, 20],
            )
        )
    story.append(Spacer(1, 3 * mm))
    story.append(PageBreak())

    # 二、本期重点
    story.append(Paragraph("二、本期重点", styles["h2"]))
    story.append(Paragraph("2.1 零销售商品", styles["h3"]))
    story.append(
        build_table(
            ["指标", "数值", "说明"],
            [
                ["零销售SKU数", fmt_num(m["zsa"]), "有库存、本期无销售"],
                ["零销售占比", f"{m['zsa'] / m['total_sku'] * 100 if m['total_sku'] else 0:.1f}%", "零销售SKU÷库存SKU"],
                ["涉及金额", fmt_money(m["zero_amt"]), "库存含税金额合计"],
                ["品类角色", "待开发", "需建立大类→角色配置"],
            ],
            [32, 42, 70],
        )
    )
    story.append(Spacer(1, 2 * mm))
    zero = store["zero_df"].head(15)
    if len(zero):
        story.append(
            build_table(
                ["商品", "规格", "大类", "库存数量", "库存金额", "品类角色"],
                [
                    [
                        r["name"],
                        r["spec"],
                        r["cat_name"],
                        fmt_num(r["qty"]),
                        fmt_money(r["amt"]),
                        "待开发",
                    ]
                    for _, r in zero.iterrows()
                ],
                [40, 18, 24, 18, 22, 22],
            )
        )
    else:
        story.append(Paragraph("无零销售商品。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("2.2 滞销品清单", styles["h3"]))
    story.append(
        build_table(
            ["指标", "数值", "说明"],
            [
                ["A级滞销", fmt_num(m["slow_a"]), "周转>200天"],
                ["B级滞销", fmt_num(m["slow_b"]), "100<周转≤200天"],
                ["合计", fmt_num(m["slow_sku"]), "周转>100天"],
                ["涉及金额", fmt_money(m["slow_amt"]), "库存含税金额合计"],
                ["品类角色", "待开发", "需建立大类→角色配置"],
            ],
            [32, 42, 70],
        )
    )
    story.append(Spacer(1, 2 * mm))
    slow = store["slow_df"]
    if len(slow):
        story.append(
            Paragraph(f"以下为完整滞销品清单，共{m['slow_sku']}个：", styles["bd"])
        )
        story.append(
            build_table(
                ["商品", "规格", "大类", "库存金额", "周转天数", "等级", "品类角色"],
                [
                    [
                        r["name"],
                        r["spec"],
                        r["cat_name"],
                        fmt_money(r["amt"]),
                        f"{r['turnover_days']:.0f}",
                        r["grade"],
                        "待开发",
                    ]
                    for _, r in slow.iterrows()
                ],
                [38, 16, 22, 20, 18, 12, 22],
            )
        )
    else:
        story.append(Paragraph("无周转>100天的滞销商品。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("2.3 库存周转与动销诊断", styles["h3"]))
    story.append(
        build_table(
            ["指标", "本店", "标杆", "差异", "说明"],
            [
                ["动销率", f"{m['ar']:.1f}%", f"{bm['ar']:.1f}%", f"{m['ar'] - bm['ar']:.1f}pp", "有库存且有销售的SKU占比"],
                ["动销SKU", fmt_num(m["zs"]), fmt_num(bm["zs"]), fmt_num(m["zs"] - bm["zs"]), "本期有销售的SKU"],
                ["零销售SKU", fmt_num(m["zsa"]), fmt_num(bm["zsa"]), fmt_num(m["zsa"] - bm["zsa"]), "有库存无销售"],
                ["SSR", fmt_metric(m["ssr"]), fmt_metric(bm["ssr"]), "待开发", "库存金额÷日均销售额"],
                ["GMROI", f"{m['gmroi']:.3f}", f"{bm['gmroi']:.3f}", f"{m['gmroi'] - bm['gmroi']:.3f}", "毛利额÷库存金额"],
                ["日均销售额", fmt_money(m["daily_sale"]), fmt_money(bm["daily_sale"]), "待开发", "销售额÷31天"],
                ["环比趋势", "待开发", "待开发", "待开发", "需上一周期销售数据"],
            ],
            [28, 34, 34, 28, 44],
        )
    )
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("2.4 库存结构分析", styles["h3"]))
    cat_struct = store["cat_struct"].head(12)
    if len(cat_struct):
        story.append(
            build_table(
                ["大类", "SKU", "库存金额", "销售金额", "动销率", "SSR(天)", "GMROI", "品类角色"],
                [
                    [
                        r["cat_name"],
                        fmt_num(r["sku"]),
                        fmt_money(r["inv_amt"]),
                        fmt_money(r["sale_amt"]),
                        f"{r['ar']:.1f}%",
                        "待开发" if r["ssr"] is None else f"{r['ssr']:.1f}",
                        f"{r['gmroi']:.3f}",
                        "待开发",
                    ]
                    for _, r in cat_struct.iterrows()
                ],
                [30, 14, 24, 24, 18, 20, 20, 22],
            )
        )
        story.append(Spacer(1, 2 * mm))

        # 结构偏差：本店库存/销售占比与标杆对比
        bench_cat = bench_store["cat_struct"]
        if len(bench_cat):
            rows = []
            target_inv = m["inv_amt"]
            target_sale = m["sa"]
            bench_inv = bm["inv_amt"]
            bench_sale = bm["sa"]
            for cat_name, g in cat_struct.groupby("cat_name"):
                bg = bench_cat[bench_cat["cat_name"] == cat_name]
                if not len(bg):
                    continue
                inv_share = g["inv_amt"].sum() / target_inv * 100 if target_inv else 0
                sale_share = g["sale_amt"].sum() / target_sale * 100 if target_sale else 0
                b_inv_share = bg["inv_amt"].sum() / bench_inv * 100 if bench_inv else 0
                b_sale_share = bg["sale_amt"].sum() / bench_sale * 100 if bench_sale else 0
                deviation = inv_share - sale_share
                if deviation > 5:
                    direction = "压缩库存/加快周转"
                elif deviation < -5:
                    direction = "加大备货/强化陈列"
                else:
                    direction = "基本匹配"
                rows.append(
                    [
                        cat_name,
                        f"{inv_share:.1f}%",
                        f"{sale_share:.1f}%",
                        f"{b_inv_share:.1f}%",
                        f"{b_sale_share:.1f}%",
                        direction,
                    ]
                )
            if rows:
                story.append(
                    build_table(
                        ["大类", "本店库存占比", "本店销售占比", "标杆库存占比", "标杆销售占比", "调整方向"],
                        rows[:12],
                        [34, 26, 26, 26, 26, 34],
                    )
                )
    story.append(Spacer(1, 3 * mm))
    story.append(PageBreak())

    # 三、经营商品建议
    story.append(Paragraph("三、经营商品建议", styles["h2"]))
    story.append(Paragraph("3.1 可叫货商品引进", styles["h3"]))
    story.append(
        build_table(
            ["指标", "数值", "说明"],
            [
                ["门店SKU总数", fmt_num(m["total_sku"]), "库存商品编码去重"],
                ["可叫货SKU数", fmt_num(m["callable_sku"]), "库存中命中可叫货清单"],
                ["可叫货在营率", f"{m['callable_rate']:.1f}%", "可叫货SKU÷门店SKU"],
                ["全省可叫货商品清单条目数", fmt_num(m["prov_callable_entries"]), "按源清单行数统计"],
                ["去重商品编码", fmt_num(m["prov_callable_unique"]), "按商品编码去重"],
                ["本店占全省比例", f"{m['prov_callable_rate']:.1f}%", "本店可叫货SKU÷去重商品编码"],
                ["全省有销门店数", "待开发", "需全省销售聚合"],
                ["全省月均销售额", "待开发", "需全省销售聚合"],
                ["预估本店月增量", "待开发", "全省月均销售额×在营率系数"],
            ],
            [38, 28, 78],
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("3.2 商品状态清理", styles["h3"]))
    status_df = store["status_df"]
    status_suggest = {
        "正常": "经营主力，保持合理库存",
        "新品": "先少量试销，观察动销",
        "淘汰": "限制叫货，不再补货",
        "清库": "加快促销，限期清理",
        "暂停": "寻找替代商品，暂缓补货",
    }
    if len(status_df):
        story.append(
            build_table(
                ["状态", "SKU数", "库存金额", "滞销SKU", "建议"],
                [
                    [
                        r["status"],
                        fmt_num(r["count"]),
                        fmt_money(r["amt"]),
                        fmt_num(r["slow_count"]),
                        status_suggest.get(r["status"], ""),
                    ]
                    for _, r in status_df.iterrows()
                ],
                [22, 24, 30, 24, 60],
            )
        )
    new_missing = store["new_missing_df"]
    new_stock = store["new_stock_df"]
    status_clean = store["status_clean_df"]

    story.append(Paragraph("3.2.1 新品整改清单", styles["h3"]))
    if len(new_missing):
        story.append(
            Paragraph(
                f"以下{len(new_missing)}个新品目标门店未进货，建议重点安排进货试销：",
                styles["bd"],
            )
        )
        story.append(
            build_table(
                ["编码", "商品名称", "品类", "整改要求"],
                [
                    [r["sku"], r["name"], r["cat_name"], "建议进货试销"]
                    for _, r in new_missing.iterrows()
                ],
                [22, 66, 48, 42],
            )
        )
    else:
        story.append(Paragraph("目标门店已覆盖全部可叫货新品。", styles["bd"]))
    if len(new_stock):
        story.append(
            Paragraph(
                f"已进货新品{len(new_stock)}个，建议跟踪首批动销：",
                styles["bd"],
            )
        )
        story.append(
            build_table(
                ["编码", "商品", "品类", "库存数量", "库存金额", "跟踪要求"],
                [
                    [
                        r["sku"],
                        r["name"],
                        r["cat_name"],
                        fmt_num(r["qty"]),
                        fmt_money(r["amt"]),
                        "跟踪首批动销",
                    ]
                    for _, r in new_stock.iterrows()
                ],
                [20, 58, 40, 18, 22, 24],
            )
        )
    story.append(Spacer(1, 2 * mm))

    for idx, (status, title, requirement) in enumerate(
        [
            ("淘汰", "淘汰商品清单", "建议不再补货，逐步下架"),
            ("清库", "清库商品清单", "建议限期促销清理"),
            ("暂停", "暂停商品清单", "建议寻找替代商品，暂缓补货"),
        ],
        start=2,
    ):
        story.append(Paragraph(f"3.2.{idx} {title}", styles["h3"]))
        clean_df = status_clean.get(status, pd.DataFrame())
        if len(clean_df):
            story.append(
                build_table(
                    ["编码", "商品", "规格", "大类", "库存数量", "库存金额", "整改要求"],
                    [
                        [
                            r["sku"],
                            r["name"],
                            r["spec"],
                            r["cat_name"],
                            fmt_num(r["qty"]),
                            fmt_money(r["amt"]),
                            requirement,
                        ]
                        for _, r in clean_df.iterrows()
                    ],
                    [18, 44, 20, 22, 16, 20, 30],
                )
            )
        else:
            story.append(Paragraph("门店无该状态在营商品。", styles["bd"]))
        story.append(Spacer(1, 2 * mm))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("3.3 门店销售排名（剔除烟酒后TOP50）", styles["h3"]))
    sales_top = store["sales_top"]
    if len(sales_top):
        story.append(
            build_table(
                ["排名", "商品", "大类", "中类", "销量", "销售额", "毛利率", "可支撑天数", "缺货风险"],
                [
                    [
                        i,
                        r["name"],
                        r["cat_big_name"],
                        r["cat_mid_name"],
                        fmt_num(r["qty"]),
                        fmt_money(r["amt"]),
                        f"{r['margin']:.1f}%",
                        f"{r['stock_days']:.0f}" if r["stock_days"] is not None else "待开发",
                        r["risk"],
                    ]
                    for i, (_, r) in enumerate(sales_top.iterrows(), 1)
                ],
                [12, 40, 22, 26, 14, 20, 16, 18, 16],
            )
        )
    else:
        story.append(Paragraph("本期无剔除烟酒后的销售商品。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))
    story.append(PageBreak())

    # 四、商品经营对标
    story.append(Paragraph("四、商品经营对标", styles["h2"]))
    story.append(Paragraph("4.1 标杆核心商品清单（2/8筛选、剔除烟酒）", styles["h3"]))
    story.append(
        Paragraph(
            f"标杆门店：{bm['name']}（{bench_store['code']}）。以下为按标杆门店销售金额累计至80%的核心商品完整清单。",
            styles["bd"],
        )
    )
    core = core_df
    if len(core):
        story.append(
            build_table(
                ["排名", "编码", "商品", "大类", "中类", "规格", "标杆月销售额"],
                [
                    [
                        i,
                        r["sku"],
                        r["name"],
                        r["cat_big_name"],
                        r["cat_mid_name"],
                        r["spec"],
                        fmt_money(r["bench_amt"]),
                    ]
                    for i, (_, r) in enumerate(core.iterrows(), 1)
                ],
                [12, 18, 44, 22, 26, 22, 26],
            )
        )
    story.append(Spacer(1, 3 * mm))

    stock_skus = store["stock_skus"]
    candidate = core_df[~core_df["sku"].isin(stock_skus)]
    story.append(Paragraph("4.2 应引进商品（标杆有、本店无库存）", styles["h3"]))
    if len(candidate):
        story.append(
            build_table(
                ["编码", "商品", "大类", "中类", "标杆月销售额", "本店状态", "全省有销门店数", "全省在营率", "预估增量"],
                [
                    [
                        r["sku"],
                        r["name"],
                        r["cat_big_name"],
                        r["cat_mid_name"],
                        fmt_money(r["bench_amt"]),
                        "无库存",
                        "待开发",
                        "待开发",
                        "待开发",
                    ]
                    for _, r in candidate.iterrows()
                ],
                [18, 40, 20, 24, 22, 18, 22, 22, 22],
            )
        )
    else:
        story.append(Paragraph("无应引进商品。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))

    sale_by_sku = store["sale_by_sku"]
    inv_by_sku = store["inv_by_sku"]
    strengthen_rows = []
    for _, r in core_df.iterrows():
        if r["sku"] not in stock_skus:
            continue
        target_amt = float(sale_by_sku.get(r["sku"], {}).get("amt", 0) or 0)
        if r["bench_amt"] <= target_amt + 1e-9:
            continue
        diff = r["bench_amt"] - target_amt
        diff_pct = diff / r["bench_amt"] * 100 if r["bench_amt"] else 0
        stock_qty = float(inv_by_sku.get(r["sku"], {}).get("qty", 0) or 0)
        sr = sale_by_sku.get(r["sku"])
        daily_qty = float(sr.get("daily_qty", 0) or 0) if sr else 0.0
        stock_days = stock_qty / daily_qty if daily_qty > 0 else None
        if target_amt <= 0 and stock_qty > 0:
            priority = "高"
        elif stock_days is not None and stock_days < 7 and diff_pct >= 30:
            priority = "高"
        elif diff_pct >= 30:
            priority = "中"
        else:
            priority = "低"
        strengthen_rows.append(
            {
                "sku": r["sku"],
                "name": r["name"],
                "cat_big_name": r["cat_big_name"],
                "cat_mid_name": r["cat_mid_name"],
                "bench_amt": r["bench_amt"],
                "target_amt": target_amt,
                "diff": diff,
                "diff_pct": diff_pct,
                "stock_days": stock_days,
                "priority": priority,
            }
        )
    strengthen_df = safe_sort(pd.DataFrame(strengthen_rows), "diff", ascending=False)
    story.append(Paragraph("4.3 应强化商品（本店已有，销售低于标杆）", styles["h3"]))
    strengthen = strengthen_df
    if len(strengthen):
        story.append(
            build_table(
                ["编码", "商品", "大类", "中类", "标杆月销售额", "本店月销售额", "差额", "差额比例", "可支撑天数", "优先级"],
                [
                    [
                        r["sku"],
                        r["name"],
                        r["cat_big_name"],
                        r["cat_mid_name"],
                        fmt_money(r["bench_amt"]),
                        fmt_money(r["target_amt"]),
                        fmt_money(r["diff"]),
                        f"{r['diff_pct']:.0f}%",
                        "待开发" if r["stock_days"] is None else f"{r['stock_days']:.0f}",
                        r["priority"],
                    ]
                    for _, r in strengthen.iterrows()
                ],
                [16, 38, 18, 22, 22, 22, 18, 18, 18, 16],
            )
        )
    else:
        story.append(Paragraph("无非烟酒核心商品需强化。", styles["bd"]))
    story.append(Spacer(1, 3 * mm))
    story.append(PageBreak())

    # 五、综合定位与目标
    story.append(Paragraph("五、综合定位与目标", styles["h2"]))
    story.append(Paragraph("5.1 综合评分概览", styles["h3"]))
    story.append(
        build_table(
            ["指标", "本店", "标杆", "差异", "说明"],
            [
                ["综合评分", f"{m['score']:.1f}({grade})", f"{bm['score']:.1f}({bench_grade})", f"{m['score'] - bm['score']:.1f}", "GMROI/动销率/SSR/SKU综合"],
                ["销售额", fmt_money(m["sa"]), fmt_money(bm["sa"]), "待开发", "含税销售额"],
                ["毛利率", f"{m['margin']:.1f}%", f"{bm['margin']:.1f}%", f"{m['margin'] - bm['margin']:.1f}pp", "毛利额÷销售额"],
                ["GMROI", f"{m['gmroi']:.3f}", f"{bm['gmroi']:.3f}", f"{m['gmroi'] - bm['gmroi']:.3f}", "毛利额÷库存金额"],
                ["动销率", f"{m['ar']:.1f}%", f"{bm['ar']:.1f}%", f"{m['ar'] - bm['ar']:.1f}pp", "有库存且有销售SKU占比"],
                ["SSR", fmt_metric(m["ssr"]), fmt_metric(bm["ssr"]), "待开发", "库存金额÷日均销售额"],
                ["库存SKU", fmt_num(m["total_sku"]), fmt_num(bm["total_sku"]), fmt_num(m["total_sku"] - bm["total_sku"]), "库存商品编码去重"],
                ["库存金额", fmt_money(m["inv_amt"]), fmt_money(bm["inv_amt"]), "待开发", "库存含税金额"],
                ["环比趋势", "待开发", "待开发", "待开发", "需上一周期数据"],
            ],
            [26, 36, 36, 28, 42],
        )
    )
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("5.2 核心指标对标表（目标值=片区中值）", styles["h3"]))
    med = medians

    def fmt_metric_by_label(label, value):
        if value is None:
            return "待开发"
        if label in ("毛利率", "动销率", "活动缺货率", "可叫货在营率"):
            return f"{value:.1f}%"
        if label == "SSR":
            return f"{value:.1f}天"
        if label in ("销售额", "库存金额", "日均销售额"):
            return fmt_money(value)
        if label == "GMROI":
            return f"{value:.3f}"
        return fmt_num(value)

    metric_rows = [
        ("综合评分", m["score"], bm["score"], med.get("score")),
        ("销售额", m["sa"], bm["sa"], med.get("sa")),
        ("毛利率", m["margin"], bm["margin"], med.get("margin")),
        ("GMROI", m["gmroi"], bm["gmroi"], med.get("gmroi")),
        ("动销率", m["ar"], bm["ar"], med.get("ar")),
        ("SSR", m["ssr"], bm["ssr"], med.get("ssr")),
        ("库存SKU", m["total_sku"], bm["total_sku"], med.get("total_sku")),
        ("库存金额", m["inv_amt"], bm["inv_amt"], med.get("inv_amt")),
        ("日均销售额", m["daily_sale"], bm["daily_sale"], med.get("daily_sale")),
        ("负库存SKU", m["neg_sku"], bm["neg_sku"], med.get("neg_sku")),
        ("零销售SKU", m["zsa"], bm["zsa"], med.get("zsa")),
        ("滞销SKU", m["slow_sku"], bm["slow_sku"], med.get("slow_sku")),
        ("活动缺货率", m["act_missing_rate"], bm["act_missing_rate"], med.get("act_missing_rate")),
        ("可叫货在营率", m["callable_rate"], bm["callable_rate"], med.get("callable_rate")),
    ]
    rows_52 = []
    for label, own, bench, mid in metric_rows:
        diff = own - bench if own is not None and bench is not None else None
        rows_52.append(
            [
                label,
                fmt_metric_by_label(label, own),
                fmt_metric_by_label(label, bench),
                fmt_metric_by_label(label, mid),
                "待开发" if diff is None else f"{diff:+.2f}",
            ]
        )
    story.append(
        build_table(
            ["指标", "本店", "标杆", "目标值(片区中值)", "差异"],
            rows_52,
            [32, 36, 36, 42, 26],
        )
    )
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("5.3 改进建议与下月目标", styles["h3"]))
    suggestions = []
    if m["neg_sku"] > 0:
        suggestions.append(f"负库存{m['neg_sku']}个，建议核查出入库核销并修正库存。")
    if m["zsa"] > 0:
        suggestions.append(f"零销售{m['zsa']}个，建议按商品状态清理或促销。")
    if m["slow_sku"] > 0:
        suggestions.append(f"滞销{m['slow_sku']}个，建议A级优先清库、B级限期促销。")
    if med.get("ar") is not None and m["ar"] < med["ar"]:
        suggestions.append(f"动销率低于片区中值{med['ar'] - m['ar']:.1f}pp，建议优化商品结构。")
    if med.get("ssr") is not None and m["ssr"] is not None and m["ssr"] > med["ssr"]:
        suggestions.append(f"SSR高于片区中值{m['ssr'] - med['ssr']:.1f}天，建议压缩高库存SKU。")
    if med.get("gmroi") is not None and m["gmroi"] < med["gmroi"]:
        suggestions.append("GMROI低于片区中值，建议提升高毛利商品占比。")
    if m["act_missing_rate"] > 0:
        suggestions.append(f"活动商品缺货率{m['act_missing_rate']:.1f}%，建议优先补足活动商品。")
    if med.get("callable_rate") is not None and m["callable_rate"] < med["callable_rate"]:
        suggestions.append("可叫货在营率低于片区中值，建议参考标杆核心清单补货。")
    if not suggestions:
        suggestions.append("各项指标相对均衡，继续保持并跟踪下期趋势。")
    for i, text in enumerate(suggestions, 1):
        story.append(Paragraph(f"{i}. {text}", styles["br"]))
        story.append(Spacer(1, 1 * mm))
    story.append(Spacer(1, 2 * mm))

    target_rows = []
    for label, current, target in [
        ("动销率", m["ar"], med.get("ar")),
        ("SSR", m["ssr"], med.get("ssr")),
        ("GMROI", m["gmroi"], med.get("gmroi")),
        ("活动缺货率", m["act_missing_rate"], med.get("act_missing_rate")),
        ("可叫货在营率", m["callable_rate"], med.get("callable_rate")),
    ]:
        if target is None:
            target_display = "待开发"
        elif label in ("动销率", "活动缺货率", "可叫货在营率"):
            target_display = f"{target:.1f}%"
        elif label == "SSR":
            target_display = f"{target:.1f}天"
        else:
            target_display = f"{target:.3f}"
        current_display = (
            f"{current:.1f}%" if isinstance(current, (int, float)) and label in ("动销率", "活动缺货率", "可叫货在营率")
            else f"{current:.1f}天" if isinstance(current, (int, float)) and label == "SSR"
            else f"{current:.3f}" if isinstance(current, (int, float)) and label == "GMROI"
            else "待开发"
        )
        target_rows.append(
            [label, current_display, target_display, "待开发", "待开发"]
        )
    story.append(
        build_table(
            ["改进方向", "现状", "下月目标", "责任人", "完成时限"],
            target_rows,
            [32, 34, 34, 32, 32],
        )
    )

    doc.build(story)
    return fn


def build_excel(store_map, core_df, outdir):
    summary_rows = []
    detail_bags = {
        "负库存": [],
        "零销售": [],
        "滞销": [],
        "临期": [],
        "活动缺货": [],
        "可叫货状态": [],
        "新品未进货": [],
        "已进货新品": [],
        "淘汰在营": [],
        "清库在营": [],
        "暂停在营": [],
        "销售TOP50": [],
        "应引进": [],
        "应强化": [],
    }

    for code, store in store_map.items():
        m = store["metrics"]
        summary_rows.append(
            {
                "门店编码": code,
                "门店名称": m["name"],
                "销售额": m["sa"],
                "毛利率%": m["margin"],
                "库存金额": m["inv_amt"],
                "库存SKU": m["total_sku"],
                "动销率%": m["ar"],
                "SSR天": m["ssr"],
                "GMROI": m["gmroi"],
                "负库存SKU": m["neg_sku"],
                "零销售SKU": m["zsa"],
                "滞销SKU": m["slow_sku"],
                "活动缺货率%": m["act_missing_rate"],
                "可叫货在营率%": m["callable_rate"],
                "全省可叫货清单条目": m["prov_callable_entries"],
                "全省可叫货去重编码": m["prov_callable_unique"],
                "综合评分": m["score"],
            }
        )

        def tag(df):
            if len(df) == 0:
                return df.copy()
            out = df.copy()
            out.insert(0, "门店编码", code)
            out.insert(1, "门店名称", m["name"])
            return out

        detail_bags["负库存"].append(tag(store["neg_df"]))
        detail_bags["零销售"].append(tag(store["zero_df"]))
        detail_bags["滞销"].append(tag(store["slow_df"]))
        detail_bags["临期"].append(tag(store["expiry_df"]))
        detail_bags["活动缺货"].append(tag(store["act_missing_df"]))
        detail_bags["可叫货状态"].append(tag(store["status_df"]))
        detail_bags["新品未进货"].append(tag(store["new_missing_df"]))
        detail_bags["已进货新品"].append(tag(store["new_stock_df"]))
        detail_bags["淘汰在营"].append(tag(store["status_clean_df"].get("淘汰", pd.DataFrame())))
        detail_bags["清库在营"].append(tag(store["status_clean_df"].get("清库", pd.DataFrame())))
        detail_bags["暂停在营"].append(tag(store["status_clean_df"].get("暂停", pd.DataFrame())))
        detail_bags["销售TOP50"].append(tag(store["sales_top"]))

        stock_skus = store["stock_skus"]
        cand = core_df[~core_df["sku"].isin(stock_skus)].copy()
        cand["门店编码"] = code
        cand["门店名称"] = m["name"]
        detail_bags["应引进"].append(cand)

        sale_by_sku = store["sale_by_sku"]
        inv_by_sku = store["inv_by_sku"]
        rows = []
        for _, r in core_df.iterrows():
            if r["sku"] not in stock_skus:
                continue
            target_amt = float(sale_by_sku.get(r["sku"], {}).get("amt", 0) or 0)
            if r["bench_amt"] <= target_amt + 1e-9:
                continue
            stock_qty = float(inv_by_sku.get(r["sku"], {}).get("qty", 0) or 0)
            sr = sale_by_sku.get(r["sku"])
            daily_qty = float(sr.get("daily_qty", 0) or 0) if sr else 0.0
            rows.append(
                {
                    "门店编码": code,
                    "门店名称": m["name"],
                    "sku": r["sku"],
                    "name": r["name"],
                    "cat_big_name": r["cat_big_name"],
                    "cat_mid_name": r["cat_mid_name"],
                    "bench_amt": r["bench_amt"],
                    "target_amt": target_amt,
                    "diff": r["bench_amt"] - target_amt,
                    "diff_pct": (r["bench_amt"] - target_amt) / r["bench_amt"] * 100,
                    "stock_days": stock_qty / daily_qty if daily_qty > 0 else None,
                }
            )
        detail_bags["应强化"].append(pd.DataFrame(rows))

    summary_df = pd.DataFrame(summary_rows).sort_values("门店编码")
    period_tag = f"{PERIOD_START.replace('-', '')}_{PERIOD_END.replace('-', '')}"
    excel_path = os.path.join(outdir, f"门店指标汇总_{period_tag}.xlsx")
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="门店概览", index=False)
        for sheet_name, frames in detail_bags.items():
            if frames:
                merged = pd.concat(frames, ignore_index=True)
                merged.to_excel(writer, sheet_name=sheet_name[:31], index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name=sheet_name[:31], index=False)
    return excel_path


def main():
    parser = argparse.ArgumentParser(description="片区逐店商品经营分析报告")
    parser.add_argument("--pkl", default=os.path.join(BASE, "dq_full_data_v2.pkl"))
    parser.add_argument(
        "--callable",
        default=os.path.join(BASE, "基础资料", "门店可叫货表格202608.xlsx"),
    )
    parser.add_argument("--district", default="杭州上城片区", help="片区名称，用于报告头")
    parser.add_argument("--period-start", default="2026-07-01", help="分析起始日期")
    parser.add_argument("--period-end", default="2026-07-31", help="分析截止日期")
    parser.add_argument("--days", type=int, default=31, help="分析天数")
    parser.add_argument("--inv-snapshot", default="2026-08-01", help="库存快照日期")
    parser.add_argument("--outdir", default=os.path.join(BASE, "片区门店报告_20260701_20260731"))
    parser.add_argument("--code", default="", help="只生成指定门店编码，便于验证")
    args = parser.parse_args()

    global styles, DISTRICT, PERIOD_START, PERIOD_END, DAYS, INV_SNAPSHOT
    DISTRICT = args.district
    PERIOD_START = args.period_start
    PERIOD_END = args.period_end
    DAYS = args.days
    INV_SNAPSHOT = args.inv_snapshot
    pdfmetrics.registerFont(TTFont("SimSun", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("SimHei", "C:/Windows/Fonts/simhei.ttf"))
    styles.update(load_styles())

    t0 = time.time()
    data = load_pkl(args.pkl)
    bench_code = data["bench"]["code"]
    print(f"Loaded pkl in {time.time() - t0:.1f}s, stores={len(data['stores'])}")

    callable_df = load_callable(args.callable)
    print(
        f"Callable: rows={len(callable_df)}, unique_code={callable_df['sku'].nunique()}"
    )

    bench_store = build_store(data, bench_code, callable_df)
    core_df = build_core_products(bench_store)
    print(f"Benchmark: {bench_code} {bench_store['metrics']['name']}, core products={len(core_df)}")

    store_map = {}
    for code in data["stores"]:
        store_map[code] = build_store(data, code, callable_df)
    medians = median_metrics(store_map)
    print(f"Built {len(store_map)} store summaries in {time.time() - t0:.1f}s")

    os.makedirs(args.outdir, exist_ok=True)
    codes = [args.code] if args.code else list(store_map)
    pdf_count = 0
    for code in codes:
        fn = generate_pdf(store_map[code], bench_store, core_df, medians, args.outdir)
        pdf_count += 1
        print(f"  PDF {pdf_count}: {os.path.basename(fn)}")

    excel_path = build_excel(store_map, core_df, args.outdir)
    print(f"Excel: {excel_path}")
    print(f"Done. PDFs={pdf_count}, elapsed={time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
