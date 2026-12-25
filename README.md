# 好市多優惠護照電子版

買之前先查：這件是不是下週就特價？把好市多優惠護照做成可搜尋、可篩選的網頁，
不用再看 YouTube 本週優惠影片。

功能靈感來自 Threads [@moomin.dad](https://www.threads.com/@moomin.dad/post/DhX8JiSD5o7)
分享的做法（太太用 Muse 做的電子版優惠護照＋想買清單），本專案為重新實作，
未使用原作者程式碼或素材。

## 功能

- 波段篩選（平日限定／第1檔四週優惠，後續波段公布後自動補上），含起訖日與剩餘天數
- 搜尋商品／分類／波段／編號；分類 chips（食品飲品、健康美容、家電3C、居家廚房、寵物、其他）
- 排序：波段順序、折扣 %、省金額、特價、即將到期
- ♥ 想買清單：存在自己瀏覽器（localStorage），顯示特價合計與共省金額，不上傳
- 「更新清單」按鈕重新抓取最新 data.json；GitHub Actions 每日台灣時間 09:30 自動更新資料

## 資料來源

價格整理自今購百科 Daybuy 公開懶人包（每波段來源連結在頁尾）。
實際售價、限購與庫存以好市多賣場標示為準。本站與好市多無關聯。

## 部署（GitHub Pages）

靜態網站，根目錄即網站根目錄：Settings → Pages → Deploy from a branch → `main` / `(root)`。
知道連結的人都能開啟；想買清單各存各的瀏覽器，互不干擾。

## 本機預覽

```sh
python3 -m http.server 8000
# 開 http://localhost:8000
python3 scripts/update_data.py   # 手動更新資料（抓 Daybuy 公開頁）
python3 scripts/seed_data.py     # 回復 2026-12-26 種子資料
```
