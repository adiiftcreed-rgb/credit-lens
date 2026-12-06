"""Build the CreditLens calculation workbook: raw source data (blue inputs) and every
ratio, flag and score as live Excel formulas, plus a cross-check against the JS engine."""
import json, pathlib
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = json.loads((ROOT / "data/companies.json").read_text())
ENG = json.loads((ROOT / "workbook/engine_output.json").read_text())
SYMS = list(D["companies"])
YEARS = D["years"]; NY = len(YEARS)
YC = {y: 3 + i for i, y in enumerate(YEARS)}          # FY2015 -> column C (3)
N, M_, L1, K, J = (L(3 + NY - 1 - k) for k in range(5))  # FY26, FY25, FY24, FY23, FY22 column letters

F = "Arial"
BLUE, BLACK, GREEN = Font(name=F, color="0000FF", size=10), Font(name=F, size=10), Font(name=F, color="008000", size=10)
BOLD, HEAD = Font(name=F, bold=True, size=10), Font(name=F, bold=True, size=12)
TITLE = Font(name=F, bold=True, size=14)
FILL_H = PatternFill("solid", fgColor="DCE6F1"); FILL_K = PatternFill("solid", fgColor="FFFF00"); FILL_S = PatternFill("solid", fgColor="F2F2F2")
thin = Border(bottom=Side(style="thin", color="BFBFBF"))
NUM, PCT, X2, X1, D2 = '#,##0;(#,##0);"-"', '0.0%;(0.0%);"-"', '0.00"x"', '0.0"x"', '0.00'

wb = Workbook()

# ---------------------------------------------------------------- README
ws = wb.active; ws.title = "README"
rows = [
    ("CreditLens: Credit Early-Warning & Integrity Score (CEWIS) calculation workbook", TITLE),
    ("Purpose: lets an examiner verify every ratio, red flag and score shown on the CreditLens dashboard from the raw source data.", BLACK),
    ("", BLACK),
    ("Sheets", HEAD),
    ("Raw: consolidated statements exactly as published on Screener.in (blue = hard-coded source input). Rs crore.", BLACK),
    ("Assumptions: every threshold, weight and coefficient used by the scores (yellow = judgement lever; change it and the scores update).", BLACK),
    ("Ratios: year-by-year credit, cash-flow, efficiency and Altman Z'' ratios (all formulas).", BLACK),
    ("Flags: the 14 forensic red-flag tests for FY2026 (formulas, weight 0/1/2).", BLACK),
    ("Scores: Beneish (partial), Piotroski, the six CEWIS pillars, CEWIS, bands, recommendation, and a cross-check against the dashboard engine.", BLACK),
    ("Sources: provenance, retrieval time and data limitations.", BLACK),
    ("", BLACK),
    ("Colour code", HEAD),
    ("Blue text = hard-coded input from source · Black = formula · Green = link to another sheet · Yellow fill = assumption you may change", BLACK),
    ("", BLACK),
    ("Data", HEAD),
    (f"Source: {D['source_name']}. Basis: {D['basis']}.", BLACK),
    (f"Retrieved: {D['retrieved_at']}. Market prices: {D['price_as_of']}. Units: {D['units']}.", BLACK),
    ("Integrity: every company-year passed five accounting identities (P&L build-up, liabilities sum, assets sum, assets = liabilities, cash-flow sum) before use.", BLACK),
]
for i, (t, f) in enumerate(rows, 1):
    ws.cell(i, 1, t).font = f
ws.column_dimensions["A"].width = 150

# ---------------------------------------------------------------- Raw
raw = wb.create_sheet("Raw")
KEYS = [("sales", "Revenue"), ("expenses", "Operating expenses"), ("ebitda", "Operating profit (EBITDA)"), ("other_income", "Other income"),
        ("interest", "Interest"), ("depreciation", "Depreciation"), ("pbt", "Profit before tax"), ("tax_pct", "Tax rate (%)"),
        ("net_profit", "Net profit"), ("eps", "EPS (Rs)"), ("payout_pct", "Dividend payout (%)"),
        ("equity_capital", "Equity capital"), ("reserves", "Reserves"), ("borrowings", "Borrowings"), ("other_liabilities", "Other liabilities"),
        ("total_liabilities", "Total liabilities"), ("fixed_assets", "Fixed assets"), ("cwip", "Capital work-in-progress"), ("investments", "Investments"),
        ("other_assets", "Other assets"), ("total_assets", "Total assets"),
        ("cfo", "Cash from operations"), ("cfi", "Cash from investing"), ("cff", "Cash from financing"), ("net_cash_flow", "Net cash flow"), ("fcf", "Free cash flow"),
        ("debtor_days", "Debtor days"), ("inventory_days", "Inventory days"), ("payable_days", "Payable days"), ("ccc", "Cash conversion cycle"),
        ("wc_days", "Working-capital days"), ("roce_src", "ROCE % (as published)")]
R = {}  # (sym,key) -> row in Raw
raw["A1"] = "Raw source data: consolidated, Rs crore (per-share in Rs, days in days, % as published)"; raw["A1"].font = TITLE
r = 3
for s in SYMS:
    co = D["companies"][s]
    raw.cell(r, 1, f"{co['name']} ({s})").font = HEAD
    raw.cell(r, 1).comment = Comment(f"Source: {co['url']} retrieved {D['retrieved_at']}", "CreditLens")
    r += 1
    raw.cell(r, 1, "Line item").font = BOLD; raw.cell(r, 2, "Key").font = BOLD
    for y, c in YC.items():
        raw.cell(r, c, y).font = BOLD; raw.cell(r, c).alignment = Alignment(horizontal="right")
    raw.cell(r, 3 + NY, "TTM / Sep-26").font = BOLD
    for c in range(1, 4 + NY):
        raw.cell(r, c).fill = FILL_H
    r += 1
    for k, lab in KEYS:
        raw.cell(r, 1, lab).font = BLACK; raw.cell(r, 2, k).font = Font(name=F, size=9, color="808080")
        for y, c in YC.items():
            v = co["annual"][k][YEARS.index(y)]
            if v is not None:
                cell = raw.cell(r, c, v); cell.font = BLUE; cell.number_format = D2 if k == "eps" else NUM
        lat = (co.get("ttm") or {}).get(k, (co.get("interim_bs") or {}).get(k))
        if lat is not None:
            raw.cell(r, 3 + NY, lat).font = BLUE; raw.cell(r, 3 + NY).number_format = NUM
        R[(s, k)] = r; r += 1
    r += 2
raw.column_dimensions["A"].width = 30; raw.column_dimensions["B"].width = 16
for c in range(3, 4 + NY):
    raw.column_dimensions[L(c)].width = 11
raw.freeze_panes = "C3"

def rw(s, k, col):            # cross-sheet reference to a raw cell
    return f"Raw!${col}${R[(s, k)]}"

# ---------------------------------------------------------------- Assumptions
A = wb.create_sheet("Assumptions")
A["A1"] = "Assumptions: thresholds, weights and coefficients (yellow cells are levers)"; A["A1"].font = TITLE
AS = {}
def put(row, key, label, val, fmt=None, note=""):
    A.cell(row, 1, label).font = BLACK
    c = A.cell(row, 2, val); c.font = BLUE; c.fill = FILL_K
    if fmt: c.number_format = fmt
    if note: A.cell(row, 3, note).font = Font(name=F, size=9, color="808080")
    AS[key] = f"Assumptions!$B${row}"
r = 3
A.cell(r, 1, "Scoring band for each input: value scoring 0 (bad) and value scoring 100 (good); linear and clamped between").font = HEAD; r += 1
A.cell(r, 1, "Input").font = BOLD; A.cell(r, 2, "Bad (0)").font = BOLD; A.cell(r, 3, "Good (100)").font = BOLD; r += 1
LIN = [("icr", "EBITDA / interest (x)", 1.5, 8), ("de", "Debt / EBITDA (x)", 6, 1), ("cfod", "CFO / debt", 0.05, 0.5),
       ("conv", "3-yr CFO / post-tax EBITDA", 0.6, 1.0), ("acc", "Accrual ratio", 0.10, -0.05), ("fcfnp", "3-yr FCF / PAT", -0.5, 0.8),
       ("gap", "3-yr debt CAGR − EBITDA CAGR", 0.20, -0.10), ("dde", "2-yr change in Debt/EBITDA (x)", 1.5, -1.0),
       ("z", "Altman Z''-EM", 3.25, 7.0), ("spr", "Core ROCE − cost of debt", -0.02, 0.10),
       ("vol", "5-yr std. dev. of operating margin", 0.08, 0.01), ("sg", "3-yr sales CAGR", -0.05, 0.15), ("roce", "Core ROCE", 0.05, 0.20),
       ("ben", "Beneish partial M (for earnings-quality score)", -1.78, -3.0)]
for k, lab, b, g in LIN:
    A.cell(r, 1, lab).font = BLACK
    for cc, v in ((2, b), (3, g)):
        c = A.cell(r, cc, v); c.font = BLUE; c.fill = FILL_K
    AS[k + "_b"], AS[k + "_g"] = f"Assumptions!$B${r}", f"Assumptions!$C${r}"; r += 1
r += 1; A.cell(r, 1, "Pillar weights (sum to 100)").font = HEAD; r += 1
for k, lab, v in (("w1", "Debt-service capacity", 25), ("w2", "Cash-earnings quality", 20), ("w3", "Leverage trajectory", 15),
                  ("w4", "Distress & returns", 15), ("w5", "Forensic integrity", 15), ("w6", "Operating resilience", 10)):
    put(r, k, lab, v); r += 1
A.cell(r, 1, "Check: weights total").font = BOLD; A.cell(r, 2, f"=SUM(B{r-6}:B{r-1})").font = BLACK; r += 2
A.cell(r, 1, "Risk bands (CEWIS lower bound)").font = HEAD; r += 1
put(r, "b_low", "Low risk → Approve", 75); r += 1
put(r, "b_mod", "Moderate risk → Approve with covenants", 60); r += 1
put(r, "b_elev", "Elevated risk → Reduce / monitor closely", 45, note="Below this: High risk → Decline / escalate"); r += 1
put(r, "flagpen", "Forensic pillar: points deducted per red-flag weight point", 10); r += 2
A.cell(r, 1, "Altman Z''-EM (Altman 2005, emerging markets)").font = HEAD; r += 1
for k, lab, v in (("z0", "Constant", 3.25), ("z1", "X1 working capital / assets", 6.56), ("z2", "X2 retained earnings (reserves) / assets", 3.26),
                  ("z3", "X3 EBIT (core) / assets", 6.72), ("z4", "X4 book equity / total liabilities", 1.05), ("zs", "Safe zone above", 5.85), ("zd", "Distress zone below", 4.35)):
    put(r, k, lab, v); r += 1
r += 1; A.cell(r, 1, "Beneish (1999) M-score coefficients").font = HEAD; r += 1
for k, lab, v in (("m0", "Constant", -4.84), ("mDSRI", "DSRI", 0.92), ("mGMI", "GMI", 0.528), ("mAQI", "AQI", 0.404), ("mSGI", "SGI", 0.892),
                  ("mDEPI", "DEPI", 0.115), ("mSGAI", "SGAI", -0.172), ("mTATA", "TATA", 4.679), ("mLVGI", "LVGI", -0.327),
                  ("mflag", "Likely-manipulator threshold", -1.78), ("mwatch", "Watch threshold", -2.22)):
    put(r, k, lab, v); r += 1
A.column_dimensions["A"].width = 52; A.column_dimensions["B"].width = 12; A.column_dimensions["C"].width = 40

# ---------------------------------------------------------------- Ratios
RT = wb.create_sheet("Ratios")
RT["A1"] = "Ratios by year (all formulas from Raw)"; RT["A1"].font = TITLE
RR = {}
RATIOS = [
    ("equity", "Book equity (Rs cr)", NUM, lambda s, c, p: f"={rw(s,'equity_capital',c)}+{rw(s,'reserves',c)}", 0),
    ("ebitcore", "Core EBIT = EBITDA − depreciation (Rs cr)", NUM, lambda s, c, p: f"={rw(s,'ebitda',c)}-{rw(s,'depreciation',c)}", 0),
    ("icr", "EBITDA / interest (x, cap 99)", X1, lambda s, c, p: f"=IF({rw(s,'interest',c)}>0,MIN(99,{rw(s,'ebitda',c)}/{rw(s,'interest',c)}),99)", 0),
    ("debt_ebitda", "Debt / EBITDA (x, 99 if EBITDA ≤ 0)", X2, lambda s, c, p: f"=IF({rw(s,'ebitda',c)}>0,{rw(s,'borrowings',c)}/{rw(s,'ebitda',c)},99)", 0),
    ("de", "Debt / equity (x)", X2, lambda s, c, p: f"={rw(s,'borrowings',c)}/({rw(s,'equity_capital',c)}+{rw(s,'reserves',c)})", 0),
    ("cfod", "CFO / debt", PCT, lambda s, c, p: f"=IF({rw(s,'borrowings',c)}>0,{rw(s,'cfo',c)}/{rw(s,'borrowings',c)},9.99)", 0),
    ("cfoe", "CFO / EBITDA", PCT, lambda s, c, p: f"={rw(s,'cfo',c)}/{rw(s,'ebitda',c)}", 0),
    ("acc", "Accrual ratio = (PAT − CFO) / avg assets", PCT, lambda s, c, p: f"=({rw(s,'net_profit',c)}-{rw(s,'cfo',c)})/AVERAGE({rw(s,'total_assets',c)},{rw(s,'total_assets',p)})", 1),
    ("roa", "ROA = PAT / avg assets", PCT, lambda s, c, p: f"={rw(s,'net_profit',c)}/AVERAGE({rw(s,'total_assets',c)},{rw(s,'total_assets',p)})", 1),
    ("roce", "Core ROCE = core EBIT / avg (equity + debt)", PCT, lambda s, c, p: f"=({rw(s,'ebitda',c)}-{rw(s,'depreciation',c)})/AVERAGE({rw(s,'equity_capital',c)}+{rw(s,'reserves',c)}+{rw(s,'borrowings',c)},{rw(s,'equity_capital',p)}+{rw(s,'reserves',p)}+{rw(s,'borrowings',p)})", 1),
    ("cod", "Cost of debt = interest / avg borrowings", PCT, lambda s, c, p: f"=IFERROR({rw(s,'interest',c)}/AVERAGE({rw(s,'borrowings',c)},{rw(s,'borrowings',p)}),\"\")", 1),
    ("spread", "Core ROCE − cost of debt", PCT, lambda s, c, p: f"=IF(ISNUMBER({{cod}}),{{roce}}-{{cod}},{{roce}})", 1),
    ("opm", "Operating margin (EBITDA / revenue)", PCT, lambda s, c, p: f"={rw(s,'ebitda',c)}/{rw(s,'sales',c)}", 0),
    ("ois", "Other income / PBT (PBT > 0)", PCT, lambda s, c, p: f"=IF({rw(s,'pbt',c)}>0,{rw(s,'other_income',c)}/{rw(s,'pbt',c)},\"\")", 0),
    ("deprate", "Depreciation / (depreciation + fixed assets)", PCT, lambda s, c, p: f"={rw(s,'depreciation',c)}/({rw(s,'depreciation',c)}+{rw(s,'fixed_assets',c)})", 0),
    ("cwip", "CWIP / (CWIP + fixed assets)", PCT, lambda s, c, p: f"={rw(s,'cwip',c)}/({rw(s,'cwip',c)}+{rw(s,'fixed_assets',c)})", 0),
    ("turn", "Asset turnover = revenue / avg assets (x)", X2, lambda s, c, p: f"={rw(s,'sales',c)}/AVERAGE({rw(s,'total_assets',c)},{rw(s,'total_assets',p)})", 1),
    ("liq", "Liquidity proxy = other assets / other liabilities (x)", X2, lambda s, c, p: f"={rw(s,'other_assets',c)}/{rw(s,'other_liabilities',c)}", 0),
    ("lev", "Borrowings / total assets", PCT, lambda s, c, p: f"={rw(s,'borrowings',c)}/{rw(s,'total_assets',c)}", 0),
    ("totlev", "(Borrowings + other liabilities) / total assets", PCT, lambda s, c, p: f"=({rw(s,'borrowings',c)}+{rw(s,'other_liabilities',c)})/{rw(s,'total_assets',c)}", 0),
    ("x1", "Z'' X1 = (other assets − other liabilities) / assets", D2, lambda s, c, p: f"=({rw(s,'other_assets',c)}-{rw(s,'other_liabilities',c)})/{rw(s,'total_assets',c)}", 0),
    ("x2", "Z'' X2 = reserves / assets", D2, lambda s, c, p: f"={rw(s,'reserves',c)}/{rw(s,'total_assets',c)}", 0),
    ("x3", "Z'' X3 = core EBIT / assets", D2, lambda s, c, p: f"=({rw(s,'ebitda',c)}-{rw(s,'depreciation',c)})/{rw(s,'total_assets',c)}", 0),
    ("x4", "Z'' X4 = equity / (borrowings + other liabilities)", D2, lambda s, c, p: f"=({rw(s,'equity_capital',c)}+{rw(s,'reserves',c)})/({rw(s,'borrowings',c)}+{rw(s,'other_liabilities',c)})", 0),
    ("z", "Altman Z''-EM", D2, lambda s, c, p: f"={AS['z0']}+{AS['z1']}*{{x1}}+{AS['z2']}*{{x2}}+{AS['z3']}*{{x3}}+{AS['z4']}*{{x4}}", 0),
    ("posttax", "Post-tax EBITDA = EBITDA − max(0, PBT × tax%)", NUM, lambda s, c, p: f"={rw(s,'ebitda',c)}-MAX(0,{rw(s,'pbt',c)}*{rw(s,'tax_pct',c)}/100)", 0),
]
r = 3
for s in SYMS:
    RT.cell(r, 1, f"{D['companies'][s]['name']} ({s})").font = HEAD; r += 1
    RT.cell(r, 1, "Ratio").font = BOLD
    for y, c in YC.items():
        RT.cell(r, c, y).font = BOLD; RT.cell(r, c).fill = FILL_H
    RT.cell(r, 1).fill = FILL_H; r += 1
    start = r
    for key, lab, fmt, fn, need_prev in RATIOS:
        RR[(s, key)] = r; r += 1
    for key, lab, fmt, fn, need_prev in RATIOS:
        row = RR[(s, key)]
        RT.cell(row, 1, lab).font = BLACK
        for y, ci in YC.items():
            if need_prev and ci == 3:
                continue
            col, prev = L(ci), L(ci - 1)
            f = fn(s, col, prev)
            for ref in ("cod", "roce", "x1", "x2", "x3", "x4"):
                f = f.replace("{" + ref + "}", f"{col}{RR[(s, ref)]}")
            cell = RT.cell(row, ci, f); cell.font = GREEN if "Raw!" in f and "+" not in f[1:] and "/" not in f else BLACK; cell.number_format = fmt
    r += 2
RT.column_dimensions["A"].width = 50
for c in range(3, 3 + NY):
    RT.column_dimensions[L(c)].width = 10
RT.freeze_panes = "C3"

def rt(s, k, col):
    return f"Ratios!${col}${RR[(s, k)]}"

# ---------------------------------------------------------------- Scores sheet (built before Flags because Flags reads Beneish)
SC = wb.create_sheet("Scores")
FL = wb.create_sheet("Flags")
wb.move_sheet("Flags", offset=-1)
SC["A1"] = "FY2026 scores: Beneish (partial), Piotroski, CEWIS pillars, recommendation and engine cross-check"; SC["A1"].font = TITLE
cols = {s: L(3 + i) for i, s in enumerate(SYMS)}
SR = {}
def hdr(ws, row, label):
    ws.cell(row, 1, label).font = HEAD; ws.cell(row, 1).fill = FILL_H
    for s, c in cols.items():
        x = ws[f"{c}{row}"]; x.value = s; x.font = BOLD; x.fill = FILL_H; x.alignment = Alignment(horizontal="right")
    ws.cell(row, 2).fill = FILL_H

def lin(x, k):
    return f"MAX(0,MIN(100,({x}-{AS[k+'_b']})/({AS[k+'_g']}-{AS[k+'_b']})*100))"

r = 3; hdr(SC, r, "Beneish M-score (partial)"); r += 1
BEN = [
    ("DSRI", "Days-sales-in-receivables index", lambda s: f"=IF(AND(ISNUMBER({rw(s,'debtor_days',N)}),N({rw(s,'debtor_days',M_)})>0),{rw(s,'debtor_days',N)}/{rw(s,'debtor_days',M_)},1)"),
    ("GMI", "Margin index (operating-margin proxy)", lambda s: f"=IF(AND({rt(s,'opm',M_)}>0,{rt(s,'opm',N)}>0),{rt(s,'opm',M_)}/{rt(s,'opm',N)},1)"),
    ("AQI", "Asset-quality index (not available: neutral)", lambda s: "=1"),
    ("SGI", "Sales growth index", lambda s: f"={rw(s,'sales',N)}/{rw(s,'sales',M_)}"),
    ("DEPI", "Depreciation index", lambda s: f"={rt(s,'deprate',M_)}/{rt(s,'deprate',N)}"),
    ("SGAI", "SG&A index (not available: neutral)", lambda s: "=1"),
    ("LVGI", "Leverage index", lambda s: f"={rt(s,'totlev',N)}/{rt(s,'totlev',M_)}"),
    ("TATA", "Total accruals / total assets", lambda s: f"=({rw(s,'net_profit',N)}-{rw(s,'cfo',N)})/{rw(s,'total_assets',N)}"),
]
for k, lab, fn in BEN:
    SC.cell(r, 1, k).font = BOLD; SC.cell(r, 2, lab).font = BLACK
    for s, c in cols.items():
        SC[f"{c}{r}"] = fn(s); SC[f"{c}{r}"].number_format = "0.000"
    SR[k] = r; r += 1
SC.cell(r, 1, "M-score").font = BOLD; SC.cell(r, 2, "−4.84 + Σ coefficient × index").font = BLACK
for s, c in cols.items():
    terms = "+".join(f"{AS['m'+k]}*{c}{SR[k]}" for k, _, _ in BEN)
    SC[f"{c}{r}"] = f"={AS['m0']}+{terms}"; SC[f"{c}{r}"].number_format = D2; SC[f"{c}{r}"].font = BOLD
SR["M"] = r; r += 1
SC.cell(r, 1, "Zone").font = BOLD
for s, c in cols.items():
    SC[f"{c}{r}"] = f'=IF({c}{SR["M"]}>{AS["mflag"]},"Likely manipulator",IF({c}{SR["M"]}>{AS["mwatch"]},"Watch","Unlikely"))'
r += 2

hdr(SC, r, "Piotroski F-score (1 = pass)"); r += 1
PIO = [
    ("ROA positive", lambda s: f"=IF({rt(s,'roa',N)}>0,1,0)"),
    ("CFO positive", lambda s: f"=IF({rw(s,'cfo',N)}>0,1,0)"),
    ("ROA improving", lambda s: f"=IF({rt(s,'roa',N)}>{rt(s,'roa',M_)},1,0)"),
    ("CFO > PAT", lambda s: f"=IF({rw(s,'cfo',N)}>{rw(s,'net_profit',N)},1,0)"),
    ("Leverage falling", lambda s: f"=IF({rt(s,'lev',N)}<={rt(s,'lev',M_)},1,0)"),
    ("Liquidity proxy improving", lambda s: f"=IF({rt(s,'liq',N)}>{rt(s,'liq',M_)},1,0)"),
    ("No dilution (bonus excluded)", lambda s: f"=IF(AND({rw(s,'equity_capital',N)}/{rw(s,'equity_capital',M_)}-1>0.01,{rw(s,'equity_capital',N)}/{rw(s,'equity_capital',M_)}-1<0.95),0,1)"),
    ("Operating margin improving", lambda s: f"=IF({rt(s,'opm',N)}>{rt(s,'opm',M_)},1,0)"),
    ("Asset turnover improving", lambda s: f"=IF({rt(s,'turn',N)}>{rt(s,'turn',M_)},1,0)"),
]
p0 = r
for lab, fn in PIO:
    SC.cell(r, 1, lab).font = BLACK
    for s, c in cols.items():
        SC[f"{c}{r}"] = fn(s)
    r += 1
SC.cell(r, 1, "F-score (0–9)").font = BOLD
for s, c in cols.items():
    SC[f"{c}{r}"] = f"=SUM({c}{p0}:{c}{r-1})"; SC[f"{c}{r}"].font = BOLD
SR["F"] = r; r += 2

# ---------------------------------------------------------------- Flags
FL["A1"] = "Forensic red-flag tests, FY2026 (value = weight if triggered, else 0)"; FL["A1"].font = TITLE
hdr(FL, 3, "Test")
fr = 4
FLAGS = [
    ("F1", "Profits not backed by cash: 3-yr CFO < 3-yr PAT", lambda s: f"=IF(AND(SUM({rw(s,'net_profit',L1)}:{rw(s,'net_profit',N).split('!')[1]})>0,SUM({rw(s,'cfo',L1)}:{rw(s,'cfo',N).split('!')[1]})<SUM({rw(s,'net_profit',L1)}:{rw(s,'net_profit',N).split('!')[1]})),2,0)"),
    ("F2", "Receivables: DSRI > 1.465 (2) or debtor days +15% and +5 days (1)", lambda s: f"=IF(OR(NOT(ISNUMBER({rw(s,'debtor_days',N)})),N({rw(s,'debtor_days',M_)})=0),0,IF(Scores!{cols[s]}${SR['DSRI']}>1.465,2,IF(AND({rw(s,'debtor_days',N)}/{rw(s,'debtor_days',M_)}-1>0.15,{rw(s,'debtor_days',N)}-{rw(s,'debtor_days',M_)}>=5),1,0)))"),
    ("F3", "Inventory build-up: inventory days +20% and +10 days", lambda s: f"=IF(OR(NOT(ISNUMBER({rw(s,'inventory_days',N)})),N({rw(s,'inventory_days',M_)})=0),0,IF(AND({rw(s,'inventory_days',N)}/{rw(s,'inventory_days',M_)}-1>0.2,{rw(s,'inventory_days',N)}-{rw(s,'inventory_days',M_)}>=10),1,0))"),
    ("F4", "Other income > 25% of PBT (1); > 40% (2)", lambda s: f"=IF(ISNUMBER({rt(s,'ois',N)}),IF({rt(s,'ois',N)}>0.4,2,IF({rt(s,'ois',N)}>0.25,1,0)),0)"),
    ("F5", "3-yr borrowings CAGR exceeds EBITDA CAGR by > 10pp", lambda s: f"=IF(AND({rw(s,'borrowings',K)}>0,{rw(s,'borrowings',N)}>0,{rw(s,'ebitda',K)}>0,{rw(s,'ebitda',N)}>0),IF(({rw(s,'borrowings',N)}/{rw(s,'borrowings',K)})^(1/3)-({rw(s,'ebitda',N)}/{rw(s,'ebitda',K)})^(1/3)>0.1,2,0),0)"),
    ("F6", "FCF negative 3 of 3 yrs and < −10% of assets (2); 2 of 3 (1)", lambda s: f"=IF(AND(COUNTIF({rw(s,'fcf',L1)}:{rw(s,'fcf',N).split('!')[1]},\"<0\")=3,SUM({rw(s,'fcf',L1)}:{rw(s,'fcf',N).split('!')[1]})<-0.1*{rw(s,'total_assets',N)}),2,IF(COUNTIF({rw(s,'fcf',L1)}:{rw(s,'fcf',N).split('!')[1]},\"<0\")>=2,1,0))"),
    ("F7", "CWIP > 25% of gross block", lambda s: f"=IF({rt(s,'cwip',N)}>0.25,1,0)"),
    ("F8", "Effective tax rate outside 15–45% (PBT > 0)", lambda s: f"=IF(AND({rw(s,'pbt',N)}>0,OR({rw(s,'tax_pct',N)}<15,{rw(s,'tax_pct',N)}>45)),1,0)"),
    ("F9", "Fresh equity: share capital +1% to +95% (bonus excluded)", lambda s: f"=IF(AND({rw(s,'equity_capital',N)}/{rw(s,'equity_capital',M_)}-1>0.01,{rw(s,'equity_capital',N)}/{rw(s,'equity_capital',M_)}-1<0.95),1,0)"),
    ("F10", "Depreciation rate slowed (DEPI > 1.077)", lambda s: f"=IF(AND(Scores!{cols[s]}${SR['DEPI']}>1.077,{rt(s,'deprate',N)}<{rt(s,'deprate',M_)}),1,0)"),
    ("F11", "Accrual ratio > 5% (1); > 10% (2)", lambda s: f"=IF({rt(s,'acc',N)}>0.1,2,IF({rt(s,'acc',N)}>0.05,1,0))"),
    ("F12", "Interest cover fell > 30% over 2 years", lambda s: f"=IF(AND({rt(s,'icr',L1)}<99,{rt(s,'icr',N)}<{rt(s,'icr',L1)}*0.7),1,0)"),
    ("F13", "Beneish partial M > −2.22 (1); > −1.78 (2)", lambda s: f"=IF(Scores!{cols[s]}${SR['M']}>{AS['mflag']},2,IF(Scores!{cols[s]}${SR['M']}>{AS['mwatch']},1,0))"),
    ("F14", "Margin up while CFO/EBITDA down > 15pp", lambda s: f"=IF(AND({rt(s,'opm',N)}>{rt(s,'opm',M_)},{rt(s,'cfoe',M_)}-{rt(s,'cfoe',N)}>0.15),1,0)"),
]
for fid, lab, fn in FLAGS:
    FL.cell(fr, 1, fid).font = BOLD; FL.cell(fr, 2, lab).font = BLACK
    for s, c in cols.items():
        FL[f"{c}{fr}"] = fn(s)
    fr += 1
FL.cell(fr, 1, "Total").font = BOLD; FL.cell(fr, 2, "Weighted red-flag points").font = BOLD
for s, c in cols.items():
    FL[f"{c}{fr}"] = f"=SUM({c}4:{c}{fr-1})"; FL[f"{c}{fr}"].font = BOLD
FLAG_TOTAL = fr
FL.column_dimensions["A"].width = 8; FL.column_dimensions["B"].width = 62
for c in cols.values():
    FL.column_dimensions[c].width = 13

# ---------------------------------------------------------------- CEWIS
hdr(SC, r, "CEWIS inputs (FY2026)"); r += 1
def sumr(s, k): return f"SUM({rw(s,k,L1)}:{rw(s,k,N).split('!')[1]})"
INP = [
    ("icr", "EBITDA / interest (x)", X1, lambda s: f"={rt(s,'icr',N)}"),
    ("de", "Debt / EBITDA (x)", X2, lambda s: f"={rt(s,'debt_ebitda',N)}"),
    ("cfod", "CFO / debt", PCT, lambda s: f"={rt(s,'cfod',N)}"),
    ("conv", "3-yr CFO / post-tax EBITDA", PCT, lambda s: f"={sumr(s,'cfo')}/SUM({rt(s,'posttax',L1)}:{rt(s,'posttax',N).split('!')[1]})"),
    ("acc", "Accrual ratio", PCT, lambda s: f"={rt(s,'acc',N)}"),
    ("fcfnp", "3-yr FCF / PAT (−1 if PAT ≤ 0)", D2, lambda s: f"=IF({sumr(s,'net_profit')}>0,{sumr(s,'fcf')}/{sumr(s,'net_profit')},-1)"),
    ("gap", "3-yr debt CAGR − EBITDA CAGR", PCT, lambda s: f"=IF(AND({rw(s,'borrowings',K)}>0,{rw(s,'borrowings',N)}>0,{rw(s,'ebitda',K)}>0,{rw(s,'ebitda',N)}>0),({rw(s,'borrowings',N)}/{rw(s,'borrowings',K)})^(1/3)-({rw(s,'ebitda',N)}/{rw(s,'ebitda',K)})^(1/3),IF({rw(s,'borrowings',N)}<={rw(s,'borrowings',K)},-0.1,0.2))"),
    ("dde", "2-yr change in Debt/EBITDA (x, capped at 10)", X2, lambda s: f"=MIN({rt(s,'debt_ebitda',N)},10)-MIN({rt(s,'debt_ebitda',L1)},10)"),
    ("z", "Altman Z''-EM", D2, lambda s: f"={rt(s,'z',N)}"),
    ("spr", "Core ROCE − cost of debt", PCT, lambda s: f"={rt(s,'spread',N)}"),
    ("vol", "5-yr std. dev. of operating margin", PCT, lambda s: f"=STDEV({rt(s,'opm',J)}:{rt(s,'opm',N).split('!')[1]})"),
    ("sg", "3-yr sales CAGR", PCT, lambda s: f"=({rw(s,'sales',N)}/{rw(s,'sales',K)})^(1/3)-1"),
    ("roce", "Core ROCE", PCT, lambda s: f"={rt(s,'roce',N)}"),
]
for k, lab, fmt, fn in INP:
    SC.cell(r, 1, lab).font = BLACK
    for s, c in cols.items():
        SC[f"{c}{r}"] = fn(s); SC[f"{c}{r}"].number_format = fmt
    SR["in_" + k] = r; r += 1
r += 1
hdr(SC, r, "Input scores (0–100)"); r += 1
for k, lab, fmt, fn in INP:
    SC.cell(r, 1, lab).font = BLACK
    for s, c in cols.items():
        SC[f"{c}{r}"] = "=" + lin(f"{c}{SR['in_'+k]}", k); SC[f"{c}{r}"].number_format = "0.0"
    SR["s_" + k] = r; r += 1
r += 1
hdr(SC, r, "Pillars (0–100)"); r += 1
PIL = [("p1", "Debt-service capacity", "w1", ["icr", "de", "cfod"]), ("p2", "Cash-earnings quality", "w2", ["conv", "acc", "fcfnp"]),
       ("p3", "Leverage trajectory", "w3", ["gap", "dde"]), ("p4", "Distress & returns", "w4", ["z", "spr"]),
       ("p5", "Forensic integrity", "w5", None), ("p6", "Operating resilience", "w6", ["vol", "sg", "roce"])]
for k, lab, w, parts in PIL:
    SC.cell(r, 1, lab).font = BLACK; SC.cell(r, 2, f"={AS[w]}").font = GREEN
    for s, c in cols.items():
        SC[f"{c}{r}"] = (f"=AVERAGE({','.join(f'{c}{SR[chr(115)+chr(95)+p]}' for p in parts)})" if parts
                         else f"=MAX(0,100-{AS['flagpen']}*Flags!{c}${FLAG_TOTAL})")
        SC[f"{c}{r}"].number_format = "0.0"
    SR[k] = r; r += 1
SC.cell(r - 6, 2).comment = Comment("Column B shows the pillar weight from Assumptions", "CreditLens")
r += 1
hdr(SC, r, "Result"); r += 1
def put_row(key, label, fn, fmt=None, bold=False):
    global r
    SC.cell(r, 1, label).font = BOLD if bold else BLACK
    for s, c in cols.items():
        SC[f"{c}{r}"] = fn(s, c)
        if fmt: SC[f"{c}{r}"].number_format = fmt
        if bold: SC[f"{c}{r}"].font = BOLD
    SR[key] = r; r += 1
put_row("cewis", "CEWIS (0–100)", lambda s, c: "=(" + "+".join(f"{c}{SR[p]}*$B${SR[p]}" for p, *_ in PIL) + ")/100", "0.0", True)
put_row("band", "Risk band", lambda s, c: f'=IF({c}{SR["cewis"]}>={AS["b_low"]},"Low risk",IF({c}{SR["cewis"]}>={AS["b_mod"]},"Moderate risk",IF({c}{SR["cewis"]}>={AS["b_elev"]},"Elevated risk","High risk")))', None, True)
put_row("flv", "Forensic level", lambda s, c: f'=IF(Flags!{c}${FLAG_TOTAL}<=2,"Low",IF(Flags!{c}${FLAG_TOTAL}<=4,"Moderate",IF(Flags!{c}${FLAG_TOTAL}<=7,"Elevated","High")))')
put_row("zone", "Altman zone", lambda s, c: f'=IF({c}{SR["in_z"]}>{AS["zs"]},"Safe",IF({c}{SR["in_z"]}>={AS["zd"]},"Grey","Distress"))')
put_row("rec", "Recommendation (with overrides)", lambda s, c: (
    f'=IF(AND({c}{SR["zone"]}="Distress",{c}{SR["in_icr"]}<2),"Decline / escalate",'
    f'IF(AND({c}{SR["flv"]}="High",{c}{SR["cewis"]}>={AS["b_elev"]}),"Reduce / monitor closely",'
    f'IF({c}{SR["cewis"]}>={AS["b_low"]},"Approve",IF({c}{SR["cewis"]}>={AS["b_mod"]},"Approve with covenants",IF({c}{SR["cewis"]}>={AS["b_elev"]},"Reduce / monitor closely","Decline / escalate")))))'), None, True)
put_row("health", "Financial Health Score", lambda s, c: f"=({c}{SR['p1']}*25+{c}{SR['p4']}*15+{c}{SR['p6']}*10)/50", "0.0")
put_row("eq", "Earnings Quality Score", lambda s, c: f"=0.7*{c}{SR['p2']}+0.3*" + lin(f"{c}{SR['M']}", "ben"), "0.0")
r += 1
hdr(SC, r, "Cross-check against the dashboard engine (engine/engine.js)"); r += 1
put_row("eng", "Engine CEWIS (hard-coded output)", lambda s, c: ENG[s]["cewis"], "0.00")
for c in cols.values():
    SC[f"{c}{SR['eng']}"].font = BLUE
put_row("diff", "Difference (workbook − engine)", lambda s, c: f"={c}{SR['cewis']}-{c}{SR['eng']}", "0.0000")
put_row("engM", "Engine Beneish M", lambda s, c: ENG[s]["m"], "0.00")
put_row("dM", "Difference M", lambda s, c: f"={c}{SR['M']}-{c}{SR['engM']}", "0.0000")
put_row("engF", "Engine flag points", lambda s, c: ENG[s]["flagPoints"], "0")
put_row("dF", "Difference flag points", lambda s, c: f"=Flags!{c}${FLAG_TOTAL}-{c}{SR['engF']}", "0")
put_row("check", "Check", lambda s, c: f'=IF(AND(ABS({c}{SR["diff"]})<0.01,ABS({c}{SR["dM"]})<0.001,{c}{SR["dF"]}=0),"MATCH","MISMATCH")', None, True)
SC.column_dimensions["A"].width = 38; SC.column_dimensions["B"].width = 40
for c in cols.values():
    SC.column_dimensions[c].width = 16
SC.freeze_panes = "C3"

# ---------------------------------------------------------------- Sources
S = wb.create_sheet("Sources")
S["A1"] = "Sources, provenance and limitations"; S["A1"].font = TITLE
S.append([]); S.append(["Company", "NSE symbol", "Source URL", "Retrieved", "Price basis", "Shareholding period"])
for c in S[3]: c.font = BOLD; c.fill = FILL_H
for s in SYMS:
    co = D["companies"][s]
    S.append([co["name"], s, co["url"], D["retrieved_at"], D["price_as_of"], co["shareholding"]["period"]])
S.append([])
for t in ["Limitations",
          "Screener.in shows condensed statements: current assets, cash and receivables are not split out, so debt is gross and Altman X1 uses other assets − other liabilities.",
          "Beneish M is partial: AQI and SGAI held at 1, GMI uses operating margin instead of gross margin.",
          "L&T's consolidated borrowings include its lending subsidiary (L&T Finance), which overstates leverage for the engineering business.",
          "FY2026 other income at JSW Steel and Adani Enterprises is large and may be one-off; confirm in annual-report notes.",
          "Weights and thresholds are judgement-based; back-test against rating downgrades and defaults before production use."]:
    S.append([t])
S[f"A{S.max_row-5}"].font = HEAD
for col, w in zip("ABCDEF", (28, 12, 55, 26, 42, 18)):
    S.column_dimensions[col].width = w
for row in S.iter_rows(min_row=4):
    for c in row:
        if c.font != HEAD and not c.font.bold:
            c.font = BLACK

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
out = ROOT / "workbook" / "CreditLens_Calculations.xlsx"
wb.save(out); print("saved", out)
