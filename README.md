# 🚦 FYP3 Traffic Backend: AI-Powered Monitoring System

這是一個基於 **FastAPI + PostgreSQL + LLM** 構建的高性能交通監控系統後端。該系統專為自動化交通數據抓取、智能語義分析及視覺路況判定而設計。

## ✨ 核心功能 (Features)

### 1. 全自動數據抓取器 (Automated Crawlers)
*   **運輸署 (TD) 實時抓取**：每分鐘從政府 XML 源獲取最新事故。
*   **Facebook 社群監控**：每小時透過 Apify 抓取路面消息群組貼文。
*   **自動時區轉換**：所有外部數據（如 FB 的 UTC 時間）自動精確轉換為香港時間 (HKT)。

### 2. 智慧 Enrichment 處理鏈
*   **雙語文本提取**：使用 DeepSeek 模型將混亂的社群貼文轉化為結構化的中英雙語數據（包含地點、方向、地標、嚴重程度）。
*   **空間感知 CCTV 匹配**：
    *   系統基於事故的 **發生點、行車方向、附近地標** 進行三點定位。
    *   在 **700m** 半徑內檢索鏡頭，並交由 LLM 判斷哪個鏡頭最能觀測到事故現場。
*   **多源視覺分析**：
    *   **FB 現場圖優先**：若貼文自帶照片，優先分析現場第一手資訊。
    *   **智慧影像描述**：調用視覺模型（Qwen-2-VL）針對 CCTV 或現場圖進行雙語路況描述，重點關注事故痕跡與車道狀態。
*   **本地交通預測**：集成 XGBoost 機器學習模型，根據事故特徵預測預計清除時間。

### 3. 穩定性與效能優化
*   **杜絕重複分析 (Anti-Redundancy)**：存入資料庫前自動比對 ID，避免對重複貼文多次呼叫 AI，節省 API 成本。
*   **智能緩衝機制 (Grace Period)**：已關閉事件會在 API 中保留 3 分鐘，確保數據不會瞬間消失，隨後自動隱藏。
*   **自動過期清理**：自動識別並關閉超過 24 小時的過期未處理事件。
*   **去 SDK 化的 API 橋接**：不依賴特定的雲端 SDK，透過通用 API Key 橋接（OpenRouter），避開地區性網絡封鎖。

## 🛠 技術棧
*   **後端框架**: FastAPI
*   **資料庫**: PostgreSQL (SQLAlchemy ORM)
*   **AI 推理**: OpenRouter (DeepSeek-V3, Qwen-2-VL-72B)
*   **機器學習**: XGBoost
*   **任務排程**: APScheduler

## 🚀 快速啟動
1.  安裝依賴：`pip install -r requirements.txt`
2.  **下載機器學習模型**：
    *   由於預測模型檔案較大，請前往 `modules/predictor/README.txt` 查看下載連結。
    *   將下載的 `.pkl` 檔案放置於 `modules/predictor/` 目錄下。
3.  配置 `.env` 中的 `OPENROUTER_API_KEY` 與 `DATABASE_URL`。
4.  一鍵啟動所有服務：
    ```bash
    python -m main all
    ```
    *   Web Server: `http://127.0.0.1:5000`
    *   API Data: `http://127.0.0.1:5000/api/data`

---
*Developed for Final Year Project (FYP3) - Stable AI Edition*
