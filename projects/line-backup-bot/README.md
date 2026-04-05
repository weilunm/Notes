# LINE 群組備份機器人

自動將 LINE 群組中的圖片、影片、音訊、檔案備份到 Google Drive，並建立 Google 試算表索引方便搜尋。

## 功能

- **自動備份**：群組內的圖片、影片、音訊、檔案自動上傳至 Google Drive
- **分類歸檔**：按 `群組名稱 / YYYY-MM` 月份資料夾自動分類
- **試算表索引**：每個群組一份 Google Sheets，記錄時間、傳送者、檔案類型、Drive 連結
- **歡迎訊息**：機器人加入群組時自動發送使用說明

## 資料夾結構

```
Google Drive 根目錄/
├── 群組A/
│   ├── 2026-01/
│   │   ├── 圖片_小明_20260115_143022.jpg
│   │   └── 影片_小華_20260120_091533.mp4
│   ├── 2026-02/
│   │   └── ...
│   └── 群組A - 備份索引 (Google Sheets)
└── 群組B/
    └── ...
```

## 前置準備

### 1. LINE Bot 設定

1. 前往 [LINE Developers Console](https://developers.line.biz/)
2. 建立 Provider 與 Messaging API Channel
3. 取得 **Channel Secret** 與 **Channel Access Token**
4. 設定 Webhook URL 為 `https://你的域名/callback`
5. 開啟 **Use webhook**，關閉 **Auto-reply messages**

### 2. Google Cloud 設定

1. 前往 [Google Cloud Console](https://console.cloud.google.com/)
2. 建立專案，啟用 **Google Drive API** 與 **Google Sheets API**
3. 建立 **Service Account**，下載金鑰 JSON 檔存為 `credentials.json`
4. 在 Google Drive 建立備份根目錄資料夾
5. 將該資料夾**共用**給 Service Account 的 email（需要「編輯者」權限）
6. 記下資料夾 ID（網址中 `folders/` 後面那段）

### 3. 環境變數

複製 `.env.example` 為 `.env` 並填入：

```bash
cp .env.example .env
```

```
LINE_CHANNEL_ACCESS_TOKEN=你的_access_token
LINE_CHANNEL_SECRET=你的_channel_secret
GOOGLE_DRIVE_FOLDER_ID=你的_drive_資料夾_id
GOOGLE_SERVICE_ACCOUNT_FILE=credentials.json
```

## 安裝與執行

```bash
# 建立虛擬環境
python3 -m venv venv
source venv/bin/activate

# 安裝相依套件
pip install -r requirements.txt

# 本地開發
python app.py

# 正式部署（使用 gunicorn）
gunicorn app:app --bind 0.0.0.0:8000 --workers 2 --threads 4
```

## 部署建議

- **Heroku**：已附 `Procfile`，直接 `git push heroku main`
- **Railway / Render**：設定啟動指令為 `gunicorn app:app --bind 0.0.0.0:$PORT`
- **Docker**：可自行撰寫 Dockerfile

## 注意事項

- LINE 群組務必開啟「**自動加入**」，機器人才能接收訊息
- LINE 免費方案每月有訊息數量限制，但 Webhook 接收不受影響
- 大型影片檔案上傳可能需要較長時間，已使用非同步處理避免 Webhook 逾時
- Service Account 的 Drive 空間預設為 15 GB，大量備份建議使用 Google Workspace 帳號
