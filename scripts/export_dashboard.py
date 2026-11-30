"""把 output/summary.json 轉成 Dashboard 用的小型 CSV（output/dash/）。"""
import csv, json, sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else "output/summary.json")
out = src.parent / "dash"; out.mkdir(exist_ok=True)
s = json.loads(src.read_text(encoding="utf-8"))


def w(name, rows):
    with open(out / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)


k = s["kpi"]; wb = s["winback"]
w("kpi", [{**{x: k[x] for x in ["customers", "orders", "revenue", "aov", "repeat_customer_rate"]},
           "period_start": s["period"][0], "period_end": s["period"][1],
           "winback_count": wb["count"], "winback_high_risk": wb["high_risk"], "winback_revenue_at_stake": wb["revenue_at_stake"],
           "holdout_cutoff": s["holdout_validation"]["cutoff"]}])
ho = {r["segment"]: r for r in s["holdout_validation"]["segments"]}
ab = s["ab_sample_size_per_arm_20pct_lift"]
w("segments", [{**{x: r[x] for x in ["segment", "segment_en", "customers", "customer_share", "revenue", "revenue_share",
                                        "avg_recency_days", "avg_frequency", "avg_monetary", "avg_order_value"]},
                "repurchase_rate_90d": ho[r["segment"]]["repurchase_rate_90d"],
                "ab_n_per_arm": ab.get(r["segment"], "")} for r in s["segments"]])
w("cohort", [{"cohort": c["cohort"], "size": c["size"], "month": i, "rate": v}
             for c in s["cohort"]["rows"] for i, v in enumerate(c["rates"]) if v is not None])
w("monthly", s["monthly"])
w("winback_top", [{"customer_id": r["customer_id"], "segment": r["segment"], "days_since": r["R"], "orders": r["F"],
                   "spend": round(r["M"]), "overdue_ratio": r["overdue_ratio"], "risk_level": r["risk_level"]} for r in wb["top10"]])
w("cross_sell", s["cross_sell_pairs"][:8])
print(sorted(p.name for p in out.iterdir()))
