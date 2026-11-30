"""零售會員分析：RFM 分群、Cohort 回購、流失喚回、營收貢獻、Holdout 驗證、A/B 樣本數。
用法：python scripts/analyze.py <online_retail_II.xlsx 或 .csv> <輸出目錄>
"""
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
HOLDOUT_DAYS = 90

SEG_ORDER = ["鑽石常客", "潛力新星", "新手上路", "流失警戒", "沉睡會員", "一般穩定"]
SEG_EN = {"鑽石常客": "Champions", "潛力新星": "Potential Loyalists", "新手上路": "New Customers",
          "流失警戒": "At Risk", "沉睡會員": "Hibernating", "一般穩定": "Need Attention"}


def load(src: Path) -> pd.DataFrame:
    if src.suffix == ".csv":
        df = pd.read_csv(src, dtype={"Invoice": str, "StockCode": str})
    else:
        df = pd.concat(pd.read_excel(src, sheet_name=None, dtype={"Invoice": str, "StockCode": str}).values())
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns={"Customer ID": "CustomerID"})
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


def clean(df: pd.DataFrame):
    raw = len(df)
    steps = {"原始列數": raw}
    df = df.drop_duplicates(); steps["去除重複後"] = len(df)
    df = df[df["CustomerID"].notna()]; steps["排除無會員ID後"] = len(df)
    df = df[~df["Invoice"].astype(str).str.startswith("C")]; steps["排除退貨/取消單後"] = len(df)
    df = df[(df["Quantity"] > 0) & (df["Price"] > 0)]; steps["排除非正數量/價格後"] = len(df)
    df = df[~df["StockCode"].astype(str).str.upper().isin(["POST", "DOT", "M", "BANK CHARGES", "AMAZONFEE", "D", "CRUK", "C2", "ADJUST", "ADJUST2", "TEST001", "TEST002", "S", "B", "PADS", "SP1002"])]
    steps["排除運費/手續費等非商品後"] = len(df)
    df = df.copy()
    df["CustomerID"] = df["CustomerID"].astype(int)
    df["Amount"] = df["Quantity"] * df["Price"]
    return df, steps


def rfm(df: pd.DataFrame, snapshot: pd.Timestamp) -> pd.DataFrame:
    g = df.groupby("CustomerID").agg(last=("InvoiceDate", "max"), first=("InvoiceDate", "min"),
                                     F=("Invoice", "nunique"), M=("Amount", "sum"))
    g["R"] = (snapshot - g["last"]).dt.days
    g["tenure"] = (snapshot - g["first"]).dt.days
    g["r_s"] = pd.qcut(g["R"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    g["f_s"] = pd.qcut(g["F"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    g["m_s"] = pd.qcut(g["M"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    fm = (g["f_s"] + g["m_s"]) / 2

    def seg(r, fm_, f):
        if r >= 4 and fm_ >= 4: return "鑽石常客"
        if r >= 4 and f == 1: return "新手上路"
        if r >= 3 and fm_ >= 2.5: return "潛力新星"
        if r <= 2 and fm_ >= 3: return "流失警戒"
        if r <= 2: return "沉睡會員"
        return "一般穩定"

    g["segment"] = [seg(r, x, f) for r, x, f in zip(g["r_s"], fm, g["F"])]
    return g


def segment_table(g: pd.DataFrame, df: pd.DataFrame) -> list:
    total_rev, total_n = g["M"].sum(), len(g)
    aov = df.groupby(["CustomerID", "Invoice"])["Amount"].sum().groupby("CustomerID").mean()
    g = g.assign(aov=aov)
    rows = []
    for s in SEG_ORDER:
        x = g[g["segment"] == s]
        if x.empty: continue
        rows.append({"segment": s, "segment_en": SEG_EN[s], "customers": int(len(x)),
                     "customer_share": round(len(x) / total_n, 4), "revenue": round(float(x["M"].sum()), 0),
                     "revenue_share": round(float(x["M"].sum() / total_rev), 4),
                     "avg_recency_days": round(float(x["R"].mean()), 1), "avg_frequency": round(float(x["F"].mean()), 2),
                     "avg_monetary": round(float(x["M"].mean()), 1), "avg_order_value": round(float(x["aov"].mean()), 1)})
    return rows


def cohort(df: pd.DataFrame, max_age=12) -> dict:
    d = df[["CustomerID", "InvoiceDate"]].copy()
    d["m"] = d["InvoiceDate"].dt.to_period("M")
    d["c"] = d.groupby("CustomerID")["m"].transform("min")
    d["age"] = (d["m"] - d["c"]).apply(lambda p: p.n)
    t = d.drop_duplicates(["CustomerID", "m"]).groupby(["c", "age"])["CustomerID"].nunique().unstack(fill_value=0)
    last = d["m"].max()
    rows = []
    for c, r in t.iterrows():
        size = int(r.get(0, 0))
        if size == 0: continue
        rates = []
        for a in range(0, max_age + 1):
            if (c + a) > last: rates.append(None)
            else: rates.append(round(float(r.get(a, 0)) / size, 4))
        rows.append({"cohort": str(c), "size": size, "rates": rates})
    # 平均曲線（依 cohort 規模加權）
    avg = []
    for a in range(0, max_age + 1):
        pairs = [(x["rates"][a], x["size"]) for x in rows if x["rates"][a] is not None]
        avg.append(round(sum(r * s for r, s in pairs) / sum(s for _, s in pairs), 4) if pairs else None)
    return {"rows": rows, "weighted_avg": avg}


def churn_list(df: pd.DataFrame, g: pd.DataFrame, snapshot: pd.Timestamp) -> pd.DataFrame:
    inv = df.drop_duplicates(["CustomerID", "Invoice"]).sort_values("InvoiceDate")
    gaps = inv.groupby("CustomerID")["InvoiceDate"].apply(lambda s: s.diff().dt.days.dropna().mean())
    x = g[g["F"] >= 2].copy()
    x["avg_gap_days"] = gaps.reindex(x.index).clip(lower=7)
    x["overdue_ratio"] = x["R"] / x["avg_gap_days"]
    x = x[(x["overdue_ratio"] >= 2) & (x["R"] >= 60)]
    x["risk_level"] = np.where(x["overdue_ratio"] >= 4, "高", "中")
    x["priority_score"] = (x["M"].rank(pct=True) * 0.6 + x["F"].rank(pct=True) * 0.4).round(3)
    x = x.sort_values(["priority_score"], ascending=False)
    cols = ["segment", "R", "F", "M", "avg_gap_days", "overdue_ratio", "risk_level", "priority_score"]
    return x[cols].round(2)


def holdout(df: pd.DataFrame, end: pd.Timestamp) -> dict:
    cut = end - pd.Timedelta(days=HOLDOUT_DAYS)
    before, after = df[df["InvoiceDate"] < cut], df[df["InvoiceDate"] >= cut]
    g = rfm(before, cut)
    fut = after.groupby("CustomerID").agg(fF=("Invoice", "nunique"), fM=("Amount", "sum"))
    aov_f = after.groupby(["CustomerID", "Invoice"])["Amount"].sum().groupby("CustomerID").mean()
    g = g.join(fut).join(aov_f.rename("fAOV"))
    g["bought"] = g["fF"].fillna(0) > 0
    rows = []
    for s in SEG_ORDER:
        x = g[g["segment"] == s]
        if x.empty: continue
        rows.append({"segment": s, "customers": int(len(x)), "repurchase_rate_90d": round(float(x["bought"].mean()), 4),
                     "revenue_per_customer_90d": round(float(x["fM"].fillna(0).mean()), 1),
                     "aov_90d_buyers": round(float(x["fAOV"].mean()), 1) if x["bought"].any() else None})
    return {"cutoff": str(cut.date()), "window_days": HOLDOUT_DAYS, "segments": rows,
            "overall_repurchase_90d": round(float(g["bought"].mean()), 4)}


def sample_size(p: float, rel_lift=0.2, alpha_z=1.96, power_z=0.8416) -> int:
    """兩比例檢定，每組所需樣本數（雙尾 α=0.05、檢定力 80%）。"""
    p2 = min(p * (1 + rel_lift), 0.999)
    pbar = (p + p2) / 2
    n = (alpha_z * math.sqrt(2 * pbar * (1 - pbar)) + power_z * math.sqrt(p * (1 - p) + p2 * (1 - p2))) ** 2 / (p2 - p) ** 2
    return int(math.ceil(n))


def cross_sell(df: pd.DataFrame, top_n=150, k=10) -> list:
    top = df.groupby("StockCode")["Invoice"].nunique().nlargest(top_n).index
    names = df[df["StockCode"].isin(top)].groupby("StockCode")["Description"].agg(lambda s: s.mode().iat[0] if not s.mode().empty else "")
    baskets = df[df["StockCode"].isin(top)].groupby("Invoice")["StockCode"].apply(lambda s: sorted(set(s)))
    n_inv = df["Invoice"].nunique()
    sup = df.groupby("StockCode")["Invoice"].nunique() / n_inv
    pair = {}
    for items in baskets:
        if len(items) > 60: items = items[:60]
        for a, b in combinations(items, 2):
            pair[(a, b)] = pair.get((a, b), 0) + 1
    rows = []
    for (a, b), c in pair.items():
        s = c / n_inv
        if c < 100: continue
        lift = s / (sup[a] * sup[b])
        rows.append({"a": str(names.get(a, a)).strip().title(), "b": str(names.get(b, b)).strip().title(),
                     "co_orders": int(c), "confidence_a_to_b": round(c / (sup[a] * n_inv), 3), "lift": round(float(lift), 1)})
    # 排除同系列不同色（名稱前段相同）以利交叉銷售
    rows = [r for r in rows if r["a"].split()[-1] != r["b"].split()[-1] or r["a"].split()[0] != r["b"].split()[0]]
    return sorted(rows, key=lambda r: (r["lift"] * math.log(r["co_orders"])), reverse=True)[:k]


def main():
    df, steps = clean(load(SRC))
    end = df["InvoiceDate"].max()
    snapshot = end + pd.Timedelta(days=1)
    g = rfm(df, snapshot)
    seg = segment_table(g, df)
    ho = holdout(df, snapshot)
    base = {r["segment"]: r["repurchase_rate_90d"] for r in ho["segments"]}
    churn = churn_list(df, g, snapshot)
    churn.to_csv(OUT / "winback_list.csv", encoding="utf-8-sig")
    g[["segment", "R", "F", "M", "r_s", "f_s", "m_s"]].to_csv(OUT / "customer_segments.csv", encoding="utf-8-sig")

    monthly = df.assign(m=df["InvoiceDate"].dt.to_period("M").astype(str)).groupby("m").agg(
        revenue=("Amount", "sum"), orders=("Invoice", "nunique"), customers=("CustomerID", "nunique")).reset_index()
    monthly["revenue"] = monthly["revenue"].round(0)

    orders = df.groupby("Invoice")["Amount"].sum()
    summary = {
        "dataset": "UCI Online Retail II（英國線上禮品零售商，B2C/B2B 混合）",
        "period": [str(df["InvoiceDate"].min().date()), str(end.date())],
        "cleaning": steps,
        "kpi": {"customers": int(g.shape[0]), "orders": int(df["Invoice"].nunique()), "revenue": round(float(df["Amount"].sum()), 0),
                "aov": round(float(orders.mean()), 1), "repeat_customer_rate": round(float((g["F"] >= 2).mean()), 4),
                "countries": int(df["Country"].nunique()), "currency": "GBP"},
        "segments": seg,
        "holdout_validation": ho,
        "ab_sample_size_per_arm_20pct_lift": {s: sample_size(p) for s, p in base.items() if 0 < p < 1},
        "cohort": cohort(df),
        "winback": {"count": int(len(churn)), "high_risk": int((churn["risk_level"] == "高").sum()),
                    "revenue_at_stake": round(float(churn["M"].sum()), 0),
                    "by_segment": churn["segment"].value_counts().to_dict(),
                    "top10": churn.head(10).reset_index().rename(columns={"CustomerID": "customer_id"}).to_dict("records")},
        "cross_sell_pairs": cross_sell(df),
        "monthly": monthly.to_dict("records"),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ["period", "cleaning", "kpi"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
