# -*- coding: gb18030 -*-
# dq_gen_reports.py - ?????? - PDF????
# ??: python dq_gen_reports.py --pkl dq_full_data.pkl --outdir "??????_<timestamp>"
# ???? dq_template.json??????
import os, pickle, time, json, sys, pandas as pd
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

t0 = time.time()

# ---- ?? ----
import argparse
parser = argparse.ArgumentParser(description="??????PDF????")
parser.add_argument("--pkl", default="dq_full_data.pkl", help="??pkl????")
parser.add_argument("--outdir", default=None, help="????(??????)")
args = parser.parse_args()

# ---- ???? ----
tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dq_template.json")
if not os.path.exists(tpl_path):
    tpl_path = os.path.join("D:/Claw/StorgeMV2", "dq_template.json")
TPL = json.load(open(tpl_path, "r", encoding="utf-8"))

# ---- ???? ----
pdfmetrics.registerFont(TTFont("SimSun", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("SimHei", "C:/Windows/Fonts/simhei.ttf"))
# ???????
F_HEI = TPL["fonts"]["hei"]  # "SimHei"
F_SONG = TPL["fonts"]["song"]  # "SimSun"

# ---- ?????? ----
def ms(nm, fn, sz, l=None, b=False, a=TA_LEFT, sa=2*mm):
    if l is None:
        l = sz * 1.5
    return ParagraphStyle(nm, fontName=fn, fontSize=sz, leading=l, bold=b, alignment=a, spaceAfter=sa)

# ???????
ST = TPL["styles"]
sh1  = ms("H1",  ST["h1"]["font"],  ST["h1"]["size"],  ST["h1"]["leading"],  ST["h1"]["bold"],  TA_CENTER, ST["h1"]["sa"]*mm)
sh2  = ms("H2",  ST["h2"]["font"],  ST["h2"]["size"],  ST["h2"]["leading"],  ST["h2"]["bold"],  TA_LEFT,   ST["h2"]["sa"]*mm)
sh3  = ms("H3",  ST["h3"]["font"],  ST["h3"]["size"],  ST["h3"]["leading"],  ST["h3"]["bold"],  TA_LEFT,   ST["h3"]["sa"]*mm)
sb   = ms("BD",  ST["bd"]["font"],  ST["bd"]["size"],  ST["bd"]["leading"],  ST["bd"]["bold"],  TA_LEFT,   ST["bd"]["sa"]*mm)
sth  = ms("TH",  ST["th"]["font"],  ST["th"]["size"],  ST["th"]["leading"],  ST["th"]["bold"],  TA_CENTER, 0)
std  = ms("TD",  ST["td"]["font"],  ST["td"]["size"],  ST["td"]["leading"],  ST["td"]["bold"],  TA_CENTER, 0)
sbr  = ms("BR",  ST["br"]["font"],  ST["br"]["size"],  ST["br"]["leading"],  ST["br"]["bold"],  TA_LEFT,   ST["br"]["sa"]*mm)

# ????????
TB = TPL["table"]
TH_BG = TB["header_bg"]  # [0.85, 0.85, 0.90]
GRID_C = TB["grid_color"]  # [0.7, 0.7, 0.7]
ALT1 = TB["row_alt1"]  # white
ALT2 = TB["row_alt2"]  # [0.95, 0.95, 0.97]
PAD_T = TB["padding_top"]
PAD_B = TB["padding_bot"]

# ??????
CM = TPL["columns_mm"]

def fv(v):
    if abs(v) >= 10000:
        return f"{v/10000:.1f}\u4e07"
    return f"{v:,.0f}"

def mt(hds, rows, cw=None):
    data = [[Paragraph(h, sth) for h in hds]]
    for r in rows:
        data.append([Paragraph(str(c), std) for c in r])
    t = Table(data, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.Color(*TH_BG)),
        ("GRID", (0,0), (-1,-1), 0.5, colors.Color(*GRID_C)),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.Color(*ALT1), colors.Color(*ALT2)]),
        ("TOPPADDING", (0,0), (-1,-1), PAD_T),
        ("BOTTOMPADDING", (0,0), (-1,-1), PAD_B),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    return t

# ---- ???? ----
TC = ["\u70df","\u5229\u7fa4","\u4e91\u70df","\u9ec4\u9e64\u697c","\u8299\u84c9\u738b","\u6cf0\u5c71","\u7ea2\u5854\u5c71","\u5357\u4eac","\u9ec4\u91d1\u53f6","\u7389\u6eaa","\u767d\u6c99","\u8d35\u70df","\u4e03\u5339\u72fc","\u53cc\u559c","\u5a07\u5b50","\u597d\u732b","\u957f\u767d\u5c71","\u91d1\u5723","\u771f\u9f99","\u51ac\u866b\u590f\u8349","\u9ec4\u5c71"]
AC = ["\u9152","\u4e94\u7cae\u6db2","\u8305\u53f0","\u6cf8\u5dde\u8001\u7a9f","\u6d0b\u6cb3","\u5251\u5357\u6625","\u53e4\u4e95","\u4e60\u9152","\u90ce\u9152","\u6c34\u4e95\u574a","\u820d\u5f97","\u6c81\u9152","\u725b\u680f\u5c71","\u7ea2\u661f","\u9752\u5c9b","\u96ea\u82b1","\u767e\u5a01","RIO","\u52b2\u9152","\u5f20\u88d5","\u957f\u57ce","\u9510\u5965","\u9a6c\u7239\u5229","\u8f69\u5c3c\u8bd7","\u4eba\u5934\u9a6c","\u82a5\u534e\u58eb","\u6c5f\u5c0f\u767d","\u53e4\u8d8a\u9f99\u5c71","\u4f1a\u7ecd\u5c71"]
def is_ta(n):
    for k in TC:
        if k in n:
            return True
    for k in AC:
        if k in n:
            return True
    return False

# ---- ???? ----
data = pickle.load(open(args.pkl, "rb"))
BD = data["bench"]
TDict = data["targets"]
inv_data = data["inv_data"]
shelf_map = data["shelf_map"]
prod_status = data.get("prod_status", {})
prod_code_to_name = data.get("prod_code_to_name", {})
store_callable = data.get("store_callable", {})
BC = BD["code"]
TL = list(TDict.values())
print(f"Data loaded {time.time()-t0:.1f}s")

# ---- ???? ----
ts = datetime.now().strftime("%Y%m%d%H%M")
if args.outdir:
    od = args.outdir
else:
    od = os.path.join("D:/Claw/StorgeMV2", f"\u5bf9\u6807\u62a5\u544a_{ts}")
os.makedirs(od, exist_ok=True)
print(f"Out: {od}")

# ---- ?????? ----
def br(d, code, tname):
    bn = BD["name"]
    bs = BD["score"]
    ts = d["score"]
    gb = "A" if bs>=85 else "B" if bs>=70 else "C" if bs>=55 else "D"
    gt = "A" if ts>=85 else "B" if ts>=70 else "C" if ts>=55 else "D"
    fn = os.path.join(od, f"\u5e93\u5b58\u5bf9\u6807\u62a5\u544a_{code}_{tname.replace(' ','').replace('/','_')}.pdf")
    doc = SimpleDocTemplate(fn, pagesize=A4, topMargin=10*mm, bottomMargin=10*mm, leftMargin=13*mm, rightMargin=13*mm)
    S = []

    j = inv_data.get(code, pd.DataFrame())
    if len(j) == 0:
        print(f"  SKIP {code}")
        return 0
    ics = set(j.iloc[:,4].astype(str).unique())
    scs = d.get("sold_codes", set())
    bcm = d.get("barcodes", {})

    # Ch1
    S.append(Paragraph("\u5e93\u5b58\u5bf9\u6807\u5206\u6790\u62a5\u544a", sh1))
    S.append(Spacer(1, 5*mm))
    S.append(Paragraph(f"\u76ee\u6807\u95e8\u5e97: {tname} ({code})", sb))
    S.append(Paragraph(f"\u5bf9\u6807\u95e8\u5e97: {bn} ({BC})", sb))
    S.append(Paragraph(f"\u5206\u6790\u5468\u671f: {d['ss']} \u81f3 {d['se']}", sb))
    S.append(Paragraph(f"\u7efc\u5408\u8bc4\u5206: \u76ee\u6807{ts:.1f}({gt}) \u6807\u6746{bs:.1f}({gb})", sb))
    S.append(Spacer(1, 5*mm))
    S.append(Paragraph("1. \u7efc\u5408\u8bc4\u5206\u6982\u89c8", sh2))
    S.append(Paragraph("\u6307\u6807\u6743\u91cd: GMROI(40%)/\u52a8\u9500\u7387(25%)/\u5e93\u5b58\u9500\u552e\u6bd4(20%)/SKU\u4e30\u5bcc\u5ea6(15%)", sb))
    S.append(Spacer(1, 3*mm))
    S.append(Paragraph("1.1 \u6838\u5fc3\u6307\u6807\u5bf9\u6bd4", sh3))
    S.append(mt(["\u6307\u6807","\u6807\u6746","\u76ee\u6807","\u5dee\u5f02"],[
        ["\u7efc\u5408\u8bc4\u5206",f"{bs:.1f}",f"{ts:.1f}",f"{ts-bs:.1f}"],
        ["\u9500\u552e\u989d",fv(BD["sa"])+"\u5143",fv(d["sa"])+"\u5143",fv(d["sa"]-BD["sa"])+"\u5143"],
        ["\u6bdb\u5229\u7387",f"{BD['margin']:.1f}%",f"{d['margin']:.1f}%",f"{d['margin']-BD['margin']:.1f}pp"],
        ["GMROI",f"{BD['gmroi']:.3f}",f"{d['gmroi']:.3f}",f"{d['gmroi']-BD['gmroi']:.3f}"],
        ["\u52a8\u9500\u7387",(f"{BD['ar']:.1f}%" + '\u542b\u5df2\u552e\u7f44') if BD['ar'] > 100 else f"{BD['ar']:.1f}%",(f"{d['ar']:.1f}%" + '\u542b\u5df2\u552e\u7f44') if d['ar'] > 100 else f"{d['ar']:.1f}%",f"{d['ar']-BD['ar']:.1f}pp"],
        ["\u5e93\u5b58\u9500\u552e\u6bd4",f"{BD['ssr']:.1f}\u5929",f"{d['ssr']:.1f}\u5929",f"{d['ssr']-BD['ssr']:.1f}\u5929"],
        ["\u5e93\u5b58SKU",f"{BD['isk']}",f"{d['isk']}",f"{d['isk']-BD['isk']}"],
        ["\u5e93\u5b58\u91d1\u989d",fv(BD["ia"])+"\u5143",fv(d["ia"])+"\u5143",fv(d["ia"]-BD["ia"])+"\u5143"],
    ], CW4 := [w*mm for w in CM["w4"]]))
    S.append(Spacer(1, 5*mm))

    # Ch2
    S.append(Paragraph("2. \u9500\u552e\u5bf9\u6807", sh2))
    S.append(Paragraph("2.1 \u6838\u5fc3\u9500\u552e\u6307\u6807", sh3))
    S.append(mt(["\u6307\u6807","\u6807\u6746","\u76ee\u6807","\u5dee\u5f02"],[
        ["\u9500\u552e\u6570\u91cf",fv(BD["sq"])+"\u4ef6",fv(d["sq"])+"\u4ef6",fv(d["sq"]-BD["sq"])+"\u4ef6"],
        ["\u9500\u552e\u989d",fv(BD["sa"])+"\u5143",fv(d["sa"])+"\u5143",fv(d["sa"]-BD["sa"])+"\u5143"],
        ["\u6bdb\u5229\u7387",f"{BD['margin']:.1f}%",f"{d['margin']:.1f}%",f"{d['margin']-BD['margin']:.1f}pp"],
        ["\u65e5\u5747\u9500\u552e\u989d",fv(BD["daily_sale"])+"\u5143",fv(d["daily_sale"])+"\u5143",fv(d["daily_sale"]-BD["daily_sale"])+"\u5143"],
    ], CW4))
    S.append(Spacer(1, 3*mm))
    S.append(Paragraph("2.2 \u9500\u552eTOP10", sh3))
    top10 = d["top_list"][:10]
    S.append(mt(["\u6392\u540d","\u7f16\u7801","\u5546\u54c1\u540d\u79f0","\u9500\u91cf","\u9500\u552e\u989d","\u6bdb\u5229\u7387"],
        [[str(ti), t["code"], t["name"][:18], str(t["qty"]), f"{t['amt']:.0f}", f"{t['margin']:.1f}%"] for ti,t in enumerate(top10,1)],
        [w*mm for w in CM["top10"]]))
    S.append(Spacer(1, 5*mm))

    # Ch3
    S.append(Paragraph("3. \u5e93\u5b58\u7ed3\u6784", sh2))
    S.append(Paragraph("3.1 \u5e93\u5b58\u603b\u91cf", sh3))
    S.append(mt(["\u6307\u6807","\u6807\u6746","\u76ee\u6807","\u5dee\u5f02"],[
        ["SKU\u6570",f"{BD['isk']}",f"{d['isk']}",f"{d['isk']-BD['isk']}"],
        ["\u5e93\u5b58\u91d1\u989d",fv(BD["ia"])+"\u5143",fv(d["ia"])+"\u5143",fv(d["ia"]-BD["ia"])+"\u5143"],
        ["\u5e73\u5747SKU\u5e93\u5b58\u989d",f"{BD['avg_sku_amt']:.0f}\u5143",f"{d['avg_sku_amt']:.0f}\u5143",f"{d['avg_sku_amt']-BD['avg_sku_amt']:.0f}\u5143"],
    ], CW4))
    S.append(Spacer(1, 3*mm))
    S.append(Paragraph("3.2 \u52a8\u9500\u7387", sh3))
    S.append(mt(["\u6307\u6807","\u6807\u6746","\u76ee\u6807","\u5dee\u5f02"],[
        ["\u52a8\u9500\u7387",(f"{BD['ar']:.1f}%" + '\u542b\u5df2\u552e\u7f44') if BD['ar'] > 100 else f"{BD['ar']:.1f}%",(f"{d['ar']:.1f}%" + '\u542b\u5df2\u552e\u7f44') if d['ar'] > 100 else f"{d['ar']:.1f}%",f"{d['ar']-BD['ar']:.1f}pp"],
        ["\u52a8\u9500SKU",f"{BD['zs']}",f"{d['zs']}",f"{d['zs']-BD['zs']}"],
        ["\u4e0d\u52a8\u9500SKU",f"{max(0,BD['isk']-BD['zs'])}",f"{max(0,d['isk']-d['zs'])}",f"{(d['isk']-d['zs'])-max(0,BD['isk']-BD['zs'])}"],
    ], CW4))
    S.append(Spacer(1, 5*mm))

    # Ch4
    S.append(Paragraph("4. \u5e93\u5b58\u5468\u8f6c", sh2))
    S.append(Paragraph("4.1 SSR", sh3))
    sd = d["ssr"] - BD["ssr"]
    S.append(mt(["\u6307\u6807","\u6807\u6746","\u76ee\u6807","\u5dee\u5f02"],[
        ["SSR",f"{BD['ssr']:.1f}\u5929",f"{d['ssr']:.1f}\u5929",f"{sd:.1f}\u5929"],
        ["\u65e5\u5747\u9500\u552e\u989d",fv(BD["daily_sale"])+"\u5143",fv(d["daily_sale"])+"\u5143",fv(d["daily_sale"]-BD["daily_sale"])+"\u5143"],
    ], CW4))
    S.append(Spacer(1, 3*mm))
    S.append(Paragraph("4.2 GMROI", sh3))
    gd = d["gmroi"] - BD["gmroi"]
    S.append(mt(["\u6307\u6807","\u6807\u6746","\u76ee\u6807","\u5dee\u5f02"],[
        ["GMROI",f"{BD['gmroi']:.3f}",f"{d['gmroi']:.3f}",f"{gd:.3f}"],
        ["\u6bdb\u5229\u989d",fv(BD["sp"])+"\u5143",fv(d["sp"])+"\u5143",fv(d["sp"]-BD["sp"])+"\u5143"],
        ["\u5e93\u5b58\u91d1\u989d",fv(BD["ia"])+"\u5143",fv(d["ia"])+"\u5143",fv(d["ia"]-BD["ia"])+"\u5143"],
    ], CW4))
    S.append(Spacer(1, 5*mm))

    # Ch5
    S.append(Paragraph("5. \u6ede\u9500\u54c1", sh2))
    S.append(Paragraph("\u5468\u8f6c>100\u5929\u7684\u5546\u54c1:", sb))
    sr=[]
    pds = d["daily_sale"] / max(d["isk"], 1)
    for _, jr in j.iterrows():
        if float(jr.iloc[7]) <= 0:
            continue
        pc = str(jr.iloc[4])
        bv = bcm.get(pc, "")
        sd2 = shelf_map.get(bv, 0) if bv else 0
        td2 = float(jr.iloc[7]) / max(0.001, pds)
        if td2 > 100:
            ew = "[\u4e34\u671f]" if sd2>0 and td2>=sd2*0.8 else ""
            sr.append([jr.iloc[5][:18], f"{float(jr.iloc[7]):.0f}", f"{float(jr.iloc[8]):.0f}", f"{td2:.0f}\u5929", ew])
            if len(sr) >= 15:
                break
    if sr:
        S.append(mt(["\u5546\u54c1","\u5e93\u5b58\u6570","\u5e93\u5b58\u91d1\u989d","\u5468\u8f6c\u5929\u6570","\u5907\u6ce8"],sr,[w*mm for w in CM["w5"]]))
    else:
        S.append(Paragraph("\u65e0\u663e\u8457\u6ede\u9500\u54c1\u3002", sb))
    S.append(Spacer(1, 5*mm))

    # Ch6
    S.append(Paragraph("6. \u96f6\u9500\u552e", sh2))
    S.append(Paragraph("\u6709\u5e93\u5b58\u65e0\u9500\u552e\u7684\u5546\u54c1:", sb))
    zr=[]
    for zc in list(ics-scs):
        zs = j[j.iloc[:,4].astype(str)==zc]
        if len(zs)>0 and float(zs.iloc[0].iloc[7])>0:
            zr.append([zs.iloc[0].iloc[5][:18], f"{float(zs.iloc[0].iloc[7]):.0f}", f"{float(zs.iloc[0].iloc[8]):.0f}"])
            if len(zr)>=15:
                break
    if zr:
        S.append(mt(["\u5546\u54c1","\u5e93\u5b58\u6570","\u5e93\u5b58\u91d1\u989d"],zr,[w*mm for w in CM["w3"]]))
    else:
        S.append(Paragraph("\u65e0\u96f6\u9500\u552e\u5546\u54c1\u3002", sb))
    S.append(Spacer(1, 5*mm))

    # Ch7
    S.append(Paragraph("7. \u8d1f\u5e93\u5b58", sh2))
    S.append(Paragraph("\u5e93\u5b58\u4e3a\u8d1f\u7684\u5f02\u5e38\u5546\u54c1:", sb))
    nr=[]
    for _, nr2 in j[j.iloc[:,7].astype(float)<0].iterrows():
        nr.append([nr2.iloc[5][:18], f"{float(nr2.iloc[7]):.0f}", f"{float(nr2.iloc[8]):.0f}"])
        if len(nr)>=15:
            break
    if nr:
        S.append(mt(["\u5546\u54c1","\u53ef\u7528\u6570\u91cf","\u5e93\u5b58\u91d1\u989d"],nr,[w*mm for w in CM["w3"]]))
    else:
        S.append(Paragraph("\u65e0\u8d1f\u5e93\u5b58\u3002", sb))
    S.append(Spacer(1, 5*mm))

    # Ch8
    S.append(Paragraph("8. \u4e34\u671f\u5546\u54c1", sh2))
    S.append(Paragraph("\u5468\u8f6c\u5929\u6570\u8d85\u4fdd\u8d28\u671f80%\u7684\u5546\u54c1:", sb))
    er=[]
    for _, jr in j.iterrows():
        if float(jr.iloc[7]) <= 0:
            continue
        pc = str(jr.iloc[4])
        bv = bcm.get(pc, "")
        sd2 = shelf_map.get(bv, 0) if bv else 0
        if sd2 <= 0:
            continue
        pdd = d["daily_sale"] / max(d["isk"], 1)
        td2 = float(jr.iloc[7]) / max(0.001, pdd)
        if td2 >= sd2 * 0.8:
            st = "\u4e34\u671f" if td2>=sd2 else "\u5173\u6ce8"
            er.append([jr.iloc[5][:16], f"{float(jr.iloc[7]):.0f}", f"{sd2}\u5929", st])
            if len(er)>=15:
                break
    if er:
        S.append(mt(["\u5546\u54c1","\u5e93\u5b58\u6570","\u4fdd\u8d28\u671f","\u72b6\u6001"],er,[w*mm for w in CM["w4e"]]))
    else:
        S.append(Paragraph("\u65e0\u4e34\u671f\u5546\u54c1\u3002", sb))
    S.append(Spacer(1, 5*mm))

    # Ch9
    S.append(Paragraph("9. \u70df\u9152\u4e13\u9879", sh2))
    S.append(Paragraph("9.1 \u70df\u9152\u5e93\u5b58:", sb))
    ti=[]
    for _, jr in j.iterrows():
        pn = str(jr.iloc[5])
        if is_ta(pn):
            ti.append([pn[:16], str(jr.iloc[4]), f"{float(jr.iloc[7]):.0f}", f"{float(jr.iloc[8]):.0f}"])
            if len(ti)>=10:
                break
    S.append(mt(["\u5546\u54c1","\u7f16\u7801","\u5e93\u5b58\u6570","\u5e93\u5b58\u91d1\u989d"],ti,[w*mm for w in CM["w4s"]]))
    S.append(Spacer(1, 3*mm))
    S.append(Paragraph("9.2 \u70df\u9152TOP10", sh3))
    tt = [t for t in d["top_list"] if is_ta(t["name"])]
    if tt:
        S.append(mt(["\u5546\u54c1","\u9500\u91cf","\u9500\u552e\u989d","\u6bdb\u5229\u7387"],
            [[t["name"][:16], str(t["qty"]), f"{t['amt']:.0f}", f"{t['margin']:.1f}%"] for t in tt[:10]],
            [w*mm for w in CM["w4t"]]))
    else:
        S.append(Paragraph("TOP50\u65e0\u70df\u9152\u5546\u54c1\u3002", sb))
    S.append(Spacer(1, 5*mm))

    # Ch10
    S.append(Paragraph("10. \u7231\u8dd1\u71c3\u52a8\u8282\u6d3b\u52a8", sh2))
    S.append(Paragraph(f"\u6d3b\u52a8\u5546\u54c1\u5171{d['act_total']}\u4e2a\uff0c\u672c\u5e97\u6709\u8d27{d['act_stocked']}\u4e2a\uff0c\u8986\u76d6\u7387{d['act_coverage']:.1f}%\u3002", sb))
    S.append(Spacer(1, 3*mm))
    S.append(mt(["\u6307\u6807","\u6570\u503c"],[
        ["\u6d3b\u52a8\u5546\u54c1\u603b\u6570",f"{d['act_total']}"],
        ["\u672c\u5e97\u6709\u8d27",f"{d['act_stocked']}"],
        ["\u8986\u76d6\u7387",f"{d['act_coverage']:.1f}%"],
    ], [w*mm for w in CM["w2"]]))
    S.append(Spacer(1, 5*mm))

        # Ch11 - 商品建议
    S.append(Paragraph("11. 商品建议", sh2))
    cs = store_callable.get(code, {})
    ctotal = cs.get("total_sku", 0)
    ccallable = cs.get("callable_sku", 0)
    cpct = cs.get("callable_pct", 0.0)
    provpct = cs.get("prov_callable_name_pct", 0.0)
    provtotal = cs.get("prov_total_callable_by_name", 0)
    by_stat = cs.get("by_status", {})
    S.append(Paragraph("11.1 指标类：可叫货商品在营率", sh3))
    S.append(mt(["指标","数值"],[
        ["门店SKU总数",f"{ctotal}"],
        ["可叫货SKU数",f"{ccallable}"],
        ["可叫货占比",f"{cpct:.1f}%"],
        ["全省可叫货商品总数",f"{provtotal}"],
        ["本店可叫货占全省比例",f"{provpct:.1f}%"],
    ], [w*mm for w in CM["w2"]]))
    S.append(Spacer(1, 5*mm))
    S.append(Paragraph("11.2 商品状态分析", sh3))
    S.append(Paragraph("以下为本店库存商品按可叫货状态维度的分布：", sb))
    stat_list = [
        ["正常", str(by_stat.get("正常", 0)), "经营主力，应保持合理库存水平"],
        ["新品", str(by_stat.get("新品", 0)), "新引进商品，建议先少量叫货观察销售情况"],
        ["淘汰", str(by_stat.get("淘汰", 0)), "计划清除商品，建议限制叫货且不再进货"],
        ["清库", str(by_stat.get("清库", 0)), "必须加大销售力度尽快清空"],
        ["暂停", str(by_stat.get("暂停", 0)), "暂停销售，建议寻找替代品裕位"]]
    S.append(mt(["状态","数量","建议"], stat_list, [w*mm for w in CM["w3s"]]))
    S.append(Spacer(1, 5*mm))
    S.append(Paragraph("11.3 产品引进建议", sh3))
    S.append(Paragraph("以下为全省可叫货清单中本店未经营的商品类别分布（按状态）：", sb))
    if provtotal > 0 and ctotal > 0:
        missing_by_status = {}
        for s in ["正常","新品","淘汰","清库","暂停"]:
            sc = by_stat.get(s, 0)
            all_with_status = sum(1 for v in prod_status.values() if v == s)
            missing_by_status[s] = max(0, all_with_status - sc)
        miss_list = [
            ["正常", str(missing_by_status["正常"]), "优先考虑引进确定有市场需求的商品"],
            ["新品", str(missing_by_status["新品"]), "可适当尝试引进历史销售数据较好的新品"],
            ["淘汰", str(missing_by_status["淘汰"]), "不建议引进，同类正常商品替代"],
            ["清库", str(missing_by_status["清库"]), "不建议引进"],
            ["暂停", str(missing_by_status["暂停"]), "暂不建议引进"]]
        S.append(mt(["状态","未经营数","建议"], miss_list, [w*mm for w in CM["w3s"]]))
        S.append(Spacer(1, 3*mm))
        # 追加四类状态商品详细清单
        # 新品：门店未经营的可引进新品；淘汰/清库/暂停：门店仍在经营的建议处理商品
        _inv_codes_set = set(j.iloc[:,4].astype(str).unique() if len(j) > 0 else [])
        # 新品清单 - 全省可叫货中门店未经营的新品
        _new_count = missing_by_status.get("新品", 0)
        if _new_count > 0:
            _new_codes = [c for c, s in prod_status.items() if s == "新品" and c not in _inv_codes_set]
            _new_items = []
            for _c in _new_codes[:50]:
                _n = prod_code_to_name.get(_c, "")
                _new_items.append([_c, _n[:20]])
            if _new_items:
                S.append(Paragraph(f"（新品）建议引进商品清单（未经营{_new_count}个，仅展示前50个）:", sb))
                S.append(mt(["编码","商品名称"], _new_items, [w*mm for w in CM["w2c"]]))
                S.append(Spacer(1, 3*mm))
        # 淘汰清单 - 门店仍在经营的建议淘汰商品
        for _ds, _label in [("淘汰","建议淘汰"),("清库","建议清库"),("暂停","建议暂停")]:
            _ds_store = by_stat.get(_ds, 0)
            if _ds_store <= 0:
                continue
            _ds_codes = [c for c, s in prod_status.items() if s == _ds and c in _inv_codes_set]
            _ds_items = []
            for _c in _ds_codes[:50]:
                _n = prod_code_to_name.get(_c, "")
                _ds_items.append([_c, _n[:20]])
            if _ds_items:
                S.append(Paragraph(f"（{_ds}）门店在营{_label}商品清单（共{len(_ds_items)}个，仅展示前50个）:", sb))
                S.append(mt(["编码","商品名称"], _ds_items, [w*mm for w in CM["w2c"]]))
                S.append(Spacer(1, 3*mm))
    else:
        S.append(Paragraph("暂无数据。", sb))
    S.append(Spacer(1, 5*mm))
    # Ch12 - 改进建议S.append(Paragraph("12. 改进建议", sh2))
    sugs=[]
    if d["ar"]<BD["ar"]:
        sugs.append(f"动销率低于标杆{BD['ar']-d['ar']:.1f}pp，建议优化商品结构，淘汰不动销SKU。")
    if d["ssr"]>BD["ssr"]*1.2:
        sugs.append(f"SSR高于标杆{(d['ssr']/max(BD['ssr'],0.01)-1)*100:.0f}%，库存周转偏慢，建议加大促销压缩库存。")
    if d["gmroi"]<BD["gmroi"]*0.8:
        sugs.append("GMROI低于标杆，库存资金效率有待提升。")
    if BD["isk"]>d["isk"]*1.3:
        sugs.append(f"SKU丰富度不足，建议参考标杆增加{BD['isk']-d['isk']}个SKU。")
    if d["act_coverage"]<50:
        sugs.append(f"活动商品覆盖率{d['act_coverage']:.1f}%，建议补货。")
    if d["neg"]>0:
        sugs.append(f"负库存{d['neg']}个，建议核查出入库核销。")
    if not sugs:
        sugs.append("各项指标较为均衡，继续保持。")
    for si, st in enumerate(sugs, 1):
        S.append(Paragraph(f"{si}. {st}", sbr))
        S.append(Spacer(1, 2*mm))
    doc.build(S)
    print(f"  OK: {os.path.basename(fn)}")
    return 1

# ---- ?? ----
tt = 0
tt += br(BD, BD["code"], BD["name"])
for d in TL:
    tt += br(d, d["code"], d["name"])
print(f"=== \u5b8c\u6210: {tt}\u4efd \u8def\u5f84: {od} ===")
print(f"\u8017\u65f6: {time.time()-t0:.1f}s")
