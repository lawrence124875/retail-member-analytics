# 零售會員分析原型（RFM・Cohort・流失喚回・AI 行銷）

以公開資料 [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) 示範電商會員經營分析流程。資料下載與計算全由 GitHub Actions 執行（`.github/workflows/analyze.yml`），結果見 `output/`。

- 分析：RFM 六群、月度 cohort 回購率、流失風險與喚回名單、各群營收貢獻、90 天 holdout 驗證
- AI 應用與 A/B 設計：`docs/playbook.md`
- 本機執行：`pip install -r requirements.txt && python scripts/analyze.py <data.csv|xlsx> output`
