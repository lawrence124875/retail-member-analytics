# HANDOFF — 零售會員分析原型（AI 實作作品集・零售會員分析）

## 狀態：已完成
- Dashboard：https://claude.ai/artifact/TZ1dmfj5iPKGrJ4aZGVaew（資料＝output/dash/*.csv 上傳的固定檔）
- 文件案例四：https://claude.ai/artifact/6RkE2HsLg8ZbJVPi57marC
- Playbook：docs/playbook.md

## 結構
- `scripts/analyze.py` → `output/summary.json`、`winback_list.csv`、`customer_segments.csv`
- `scripts/export_dashboard.py` → `output/dash/*.csv`（Dashboard 用；`actions.csv` 為手寫行銷方案）
- `.github/workflows/analyze.yml`：下載（快取）→ 計算 → 匯出 → 自動 commit `output/`
- `dashboard/index.html`：Dashboard 頁面原始碼備份

## 待辦（完成即刪）
- [ ] 打開 Dashboard 一次確認圖表顯示正常（首次未有人開啟，未經頁面檢查）

## 若重跑資料
改程式 push 到 main → Actions 自動重算 → 把 output/dash/*.csv 重新上傳到 Dashboard（數字會變，案例四也要同步）。
