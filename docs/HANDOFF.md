# HANDOFF — 零售會員分析原型（東森購物應徵作品・案例四）

## 目標
UCI Online Retail II → RFM 6 群、月度 cohort、流失喚回名單、各群營收貢獻 → AI 行銷建議/文案＋人工覆核 → A/B 與 KPI → Dashboard＋文件「東森購物 AI 實作案例」案例四。

## 結構
- `scripts/analyze.py`：全部計算；輸出 `output/summary.json`（摘要）、`winback_list.csv`、`customer_segments.csv`
- `.github/workflows/analyze.yml`：下載資料（快取）→ 計算 → 自動 commit `output/`
- `docs/playbook.md`：分群行銷建議、文案、A/B 設計、人工覆核流程

## 待辦（完成即刪）
- [ ] 推上 repo，跑 Actions，讀 `output/summary.json`
- [ ] 以實際數字寫 `docs/playbook.md`
- [ ] Dashboard artifact
- [ ] 案例四加入文件 https://claude.ai/artifact/6RkE2HsLg8ZbJVPi57marC

## 方法備註
- 清理：去重、排除無會員 ID、C 開頭取消單、非正數量/價格、運費等非商品代碼
- 分群：R/F/M 五分位；FM=(F+M)/2；規則見 `rfm()`
- 驗證：以最後 90 天為 holdout，用之前資料分群，看各群 90 天實際回購率/營收（分群是否有預測力）
- 流失：F≥2 且 距上次購買 ≥ 2×個人平均回購間隔 且 ≥60 天；≥4× 為高風險
- A/B 樣本數：兩比例檢定，α=0.05、power 80%、相對提升 20%
