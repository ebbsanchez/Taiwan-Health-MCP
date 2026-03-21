# 用 AI 讀懂台灣醫療資料：Taiwan Health MCP 完整使用教學

> **你有沒有想過，當你拿到一份健康檢查報告，卻看不懂那些英文縮寫和數字的時候，AI 能幫你做什麼？**
> 或者，當你不確定手邊那顆藥是什麼、能不能和另一顆藥一起吃，有沒有一個工具可以即時告訴你答案？

這篇文章要介紹的 **Taiwan Health MCP**，正是為了解決這些問題而生的開源專案。它將台灣的醫療資料庫——包括 ICD-10 診斷碼、食藥署藥品資訊、健康食品資料、LOINC 檢驗碼、臨床指引——全部整合進 Claude AI，讓你用自然語言就能查詢專業的醫療資訊。

---

## 這篇文章適合誰？

- 對 AI × 醫療應用感興趣的開發者
- 想在 Claude Desktop 上擴充醫療查詢能力的使用者
- 正在學習 MCP（Model Context Protocol）的工程師
- 希望了解 FHIR、ICD-10、LOINC 如何與 AI 整合的研究者

即使你沒有醫療背景，這篇文章也會帶你一步步理解並上手。

---

## 第一關：理解 MCP 是什麼

在開始之前，我們先花一分鐘理解一個關鍵概念：**MCP（Model Context Protocol）**。

想像 Claude 是一個聰明的助理，但它原本只活在文字的世界裡，無法直接查資料庫、呼叫 API、讀取你的本地檔案。MCP 就是一個「橋樑協議」，讓 Claude 可以透過標準化的方式，連接到外部工具和資料來源。

```
你的問題
   ↓
Claude AI
   ↓  (透過 MCP 協議)
Taiwan Health MCP Server
   ↓
台灣 FDA API、ICD-10 資料庫、LOINC 碼、臨床指引...
   ↓
結構化的醫療資料
   ↓
Claude 整合後的智慧回答
```

**Taiwan Health MCP** 就是扮演這個中間 Server 的角色，提供 40 個醫療工具給 Claude 使用。

---

## 第二關：認識 Taiwan Health MCP 能做什麼

在動手安裝之前，先看看這個工具的能力範圍，讓你有個期待：

| 功能類別 | 具體能力 | 使用情境舉例 |
|---------|---------|------------|
| **ICD-10 診斷碼** | 搜尋、推論、差異診斷 | 「糖尿病有哪些細分診斷碼？」 |
| **藥品查詢** | 搜尋、成分、外觀辨識 | 「這顆橢圓形白色藥片是什麼藥？」 |
| **健康食品** | 查詢、疾病關聯分析 | 「高血壓患者適合吃哪些健康食品？」 |
| **LOINC 檢驗** | 代碼搜尋、參考值查詢、報告解讀 | 「我的 HbA1c 是 7.2%，正常嗎？」 |
| **臨床指引** | 台灣醫學會指引搜尋 | 「高血壓的第一線治療選項是什麼？」 |
| **FHIR 轉換** | 轉換為標準 FHIR R4 資源 | 將診斷碼轉成 FHIR Condition 資源 |
| **TWCore IG** | 台灣 FHIR 核心實作指引 | 查詢 30 個 CodeSystem 資源 |

光看這張表，你應該能感受到這個專案的企圖心：它試圖把台灣醫療資料生態系統中最重要的幾塊拼圖，全部整合到 AI 的工作流程裡。

---

## 第三關：環境準備與安裝

### 系統需求確認

開始之前，請確認你的環境符合以下條件：

- **Python** 3.8 以上
- **Docker**（推薦，省去環境設定的麻煩）
- **Claude Desktop**（稍後會說明如何連接）
- 至少 **4GB RAM** 和 **2GB 硬碟空間**
- 穩定的網路連線（FDA API 資料同步需要）

### 步驟一：取得專案

```bash
git clone https://github.com/healthymind-tech/Taiwan-Health-MCP.git
cd Taiwan-Health-MCP
```

### 步驟二：準備 ICD-10 資料

Taiwan Health MCP 需要台灣衛福部的 ICD-10 中文化 Excel 檔案。這份資料不在 repo 裡，需要另外取得（通常可以從衛福部官網或相關醫療機構取得）。

取得後，將 Excel 檔案放置到 `data/` 目錄：

```bash
ls data/
# 應該看到類似這樣的檔案：
# 1.2023年中文版ICD-10-CM_PCS_xxxx.xlsx
```

### 步驟三：選擇安裝方式

**方式 A：Docker（推薦新手）**

這是最省事的方式，一行指令就能啟動所有服務：

```bash
# 複製設定範本
cp .env.example .env

# 啟動服務（背景執行）
docker-compose up -d

# 確認服務正在運行
docker-compose ps
```

成功的話，你會看到服務狀態是 `Up`，並且 port 8000 已開啟。

**方式 B：手動安裝（適合想了解細節的開發者）**

```bash
# 建立 Python 虛擬環境
python -m venv venv
source venv/bin/activate  # Windows 用: venv\Scripts\activate

# 安裝相依套件
pip install -r requirements.txt

# 啟動服務
python src/server.py
```

### 步驟四：確認服務正常運行

```bash
# 查看服務日誌，確認初始化成功
docker-compose logs -f

# 正常情況下你會看到類似：
# INFO - ICD service initialized: 87,432 codes loaded
# INFO - Drug service initialized: FDA API sync scheduled
# INFO - Lab service initialized: 30 LOINC codes loaded
# INFO - Server started on port 8000
```

如果看到這些訊息，恭喜你！服務已成功啟動。

---

## 第四關：連接 Claude Desktop

服務啟動後，下一步是讓 Claude Desktop 知道這個 MCP Server 的存在。

### 設定 Claude Desktop

找到 Claude Desktop 的設定檔（通常在以下位置）：

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

編輯這個 JSON 檔案，加入 Taiwan Health MCP 的設定：

```json
{
  "mcpServers": {
    "taiwan-health": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "http://localhost:8000/mcp"
      ]
    }
  }
}
```

> **提示**：如果你用的是 stdio 模式（直接執行 Python），設定方式會稍有不同。請參考專案的 `.env.example` 說明，根據你的 `MCP_TRANSPORT` 設定做調整。

儲存後，**重新啟動 Claude Desktop**。

### 驗證連線成功

重啟後，在 Claude Desktop 的對話框輸入：

```
請列出你現在可以使用的醫療相關工具
```

如果連線成功，Claude 會回答它擁有多少個台灣醫療工具可以使用。這表示整個連線鏈路已經打通了！

---

## 第五關：開始使用——藥品查詢實戰

現在進入最有趣的部分：實際使用這些工具。

### 情境一：辨識不知名藥錠

假設你在家裡找到一顆藥，不確定是什麼，想查詢。你可以直接問 Claude：

**你的輸入：**
```
我找到一顆橢圓形、白色的藥錠，上面有刻印「500」，
請幫我查查這可能是什麼藥？
```

**Claude 會使用 `identify_unknown_pill` 工具**，從台灣食藥署資料庫中，根據外觀特徵搜尋可能的藥品，並回覆：

```
根據台灣食藥署資料庫，符合白色橢圓形、刻印「500」的藥品有幾種可能：

1. 乙醯胺酚錠 500mg（普拿疼等品牌）
   - 成分：Acetaminophen 500mg
   - 適應症：解熱、止痛

2. [其他可能藥品...]

⚠️ 重要提醒：外觀辨識僅供參考，實際用藥請諮詢藥師或醫師確認。
```

### 情境二：查詢藥品詳細資訊

如果你想知道一個藥品的完整資訊：

**你的輸入：**
```
幫我查詢「阿斯匹靈」的詳細資訊，包括成分、適應症和注意事項
```

**Claude 會使用 `search_drug_info` 和 `get_drug_details` 工具**，從食藥署資料庫拉取完整資料，包括：
- 藥品許可字號
- 主要成分與含量
- 適應症說明
- ATC 藥物分類碼
- 外觀描述

---

## 第六關：ICD-10 診斷碼——醫療記錄的密碼

ICD-10 是全球通用的診斷編碼系統，但那些英數字混合的代碼對一般人來說像天書。Taiwan Health MCP 整合了台灣衛福部的中文化版本，讓你可以用中文查詢。

### 情境三：搜尋診斷碼

**你的輸入：**
```
我想了解「第二型糖尿病」的 ICD-10 診斷碼有哪些？
包含有慢性腎臟病併發症的情況
```

**Claude 會使用 `search_medical_codes` 工具**，搜尋相關診斷碼：

```
第二型糖尿病相關 ICD-10-CM 診斷碼：

主要代碼：
• E11    - 第二型糖尿病
• E11.0  - 第二型糖尿病合併高血糖高滲透壓併發症

合併慢性腎臟病：
• E11.65 - 第二型糖尿病合併高血糖
• E11.641 - 第二型糖尿病合併糖尿病性慢性腎臟病，第一期
• E11.642 - 第二型糖尿病合併糖尿病性慢性腎臟病，第二期
• E11.643 - 第二型糖尿病合併糖尿病性慢性腎臟病，第三期
...
```

### 情境四：診斷-處置相容性確認

這個功能特別實用，可以確認某個診斷碼和處置碼是否在臨床上相符合：

**你的輸入：**
```
診斷碼 E11（第二型糖尿病）搭配胰島素注射的 ICD-10-PCS 處置碼，
這樣的組合臨床上合理嗎？
```

**Claude 會使用 `check_medical_conflict` 工具**進行相容性檢查，協助發現潛在的編碼錯誤。

---

## 第七關：健康檢查報告解讀

這可能是最多人會覺得實用的功能。每年做健康檢查，拿回一疊報告卻看不懂？現在可以請 Claude 幫你解讀。

### 情境五：單項數值解讀

**你的輸入：**
```
我的健檢報告顯示：
- HbA1c（糖化血色素）：7.2%
- 空腹血糖：132 mg/dL

請問這兩個數值正常嗎？需要注意什麼？
```

**Claude 會使用 `interpret_lab_result` 工具**，對照 LOINC 標準和年齡性別適當的參考值：

```
根據 LOINC 標準參考值分析：

HbA1c（糖化血色素）：7.2%
• LOINC Code：4548-4
• 正常範圍：< 5.7%
• 您的數值：7.2% → 超出正常範圍
• 臨床意義：7.0-7.9% 屬於糖尿病控制範圍
  （美國糖尿病協會目標值為 < 7%）

空腹血糖：132 mg/dL
• LOINC Code：2345-7
• 正常範圍：70-99 mg/dL
• 您的數值：132 mg/dL → 高於正常值
• 臨床意義：≥ 126 mg/dL 符合糖尿病診斷標準

⚠️ 建議事項：
這兩項數值均超出正常範圍，建議盡快就醫，由醫師進行完整評估和診療。
```

### 情境六：整份報告批次解讀

如果你有多項數值想一次確認：

**你的輸入：**
```
請幫我解讀以下健檢數值（38歲男性）：
- 總膽固醇：245 mg/dL
- HDL 膽固醇：38 mg/dL
- LDL 膽固醇：178 mg/dL
- 三酸甘油酯：320 mg/dL
- 肌酸酐：1.3 mg/dL
- eGFR：65 mL/min
```

**Claude 會使用 `batch_interpret_lab_results` 工具**，一次性分析多個數值，並給出整合性的風險評估。

---

## 第八關：進階應用——FHIR 資源生成

這個部分比較偏向技術用途，但對於在開發醫療系統的工程師來說非常有價值。

### 什麼是 FHIR？

FHIR（Fast Healthcare Interoperability Resources）是目前國際主流的醫療資料交換標準。台灣的電子病歷交換規範也逐漸採用 FHIR 格式。

### 情境七：ICD-10 轉 FHIR Condition

**你的輸入：**
```
請將 ICD-10 診斷碼 E11.65（第二型糖尿病合併高血糖）
轉換為 FHIR R4 的 Condition 資源格式（JSON）
```

**Claude 會使用 `icd_to_fhir_condition` 工具**，生成符合 FHIR R4 標準的 JSON 資源：

```json
{
  "resourceType": "Condition",
  "id": "diabetes-type2-hyperglycemia",
  "meta": {
    "profile": ["https://twcore.mohw.gov.tw/ig/twcore/StructureDefinition/Condition-twcore"]
  },
  "clinicalStatus": {
    "coding": [{
      "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
      "code": "active"
    }]
  },
  "code": {
    "coding": [{
      "system": "http://hl7.org/fhir/sid/icd-10-cm",
      "code": "E11.65",
      "display": "第二型糖尿病合併高血糖"
    }]
  },
  "subject": {
    "reference": "Patient/example"
  }
}
```

這個功能對於需要將舊有醫療記錄遷移到 FHIR 系統的開發者，可以省下大量手動轉換的時間。

---

## 第九關：查詢台灣臨床指引

Taiwan Health MCP 內建了台灣各醫學會的臨床實作指引，讓 Claude 能提供符合台灣醫療環境的建議。

### 情境八：查詢疾病治療指引

**你的輸入：**
```
根據台灣的臨床指引，高血壓的第一線藥物治療選項有哪些？
對於合併糖尿病的患者又有什麼特殊考量？
```

**Claude 會使用 `search_clinical_guideline` 工具**，查詢台灣高血壓治療指引，回覆根據台灣醫療環境制定的建議，而非僅依賴歐美指引。

---

## 第十關：完整實戰工作流程

現在讓我們把前面學到的東西整合起來，示範一個完整的臨床工作流程：

### 情境：病患來診，主訴血糖控制不佳

**Step 1 - 確認診斷碼**
```
請搜尋「第二型糖尿病合併慢性腎臟病第三期」的 ICD-10 診斷碼
```

**Step 2 - 查詢處方藥品**
```
請查詢 Metformin 500mg 的台灣食藥署核准資訊，
並確認是否有腎功能不全的使用禁忌
```

**Step 3 - 解讀最近的檢驗數值**
```
病患最新檢驗：HbA1c 8.5%、eGFR 42、尿蛋白 +2
請解讀這些數值的臨床意義
```

**Step 4 - 查詢臨床指引**
```
根據台灣糖尿病學會指引，eGFR 42 的糖尿病患者，
Metformin 的使用建議是什麼？
```

**Step 5 - 生成 FHIR 資源**
```
請將診斷轉換為 FHIR Condition 資源，
並生成 Metformin 的 FHIR Medication 資源
```

透過這樣的流程，原本需要翻查多個系統、查詢多個資料庫的工作，現在在一個對話介面裡就能完成。

---

## 常見問題與疑難排解

### Q：服務啟動後找不到 ICD-10 資料

```bash
# 確認 Excel 檔案是否在 data/ 目錄
ls data/*.xlsx

# 查看錯誤日誌
docker-compose logs | grep "ERROR"
```

**解決**：確認 `.xlsx` 檔案名稱包含正確關鍵字，服務會自動掃描 `data/` 目錄下的 Excel 檔案。

### Q：Claude Desktop 看不到 MCP 工具

1. 確認服務是否正常運行：`docker-compose ps`
2. 確認 `claude_desktop_config.json` 的路徑和格式正確
3. **重新啟動** Claude Desktop（這步驟常被遺忘）
4. 查看 Claude Desktop 的 MCP 連線狀態

### Q：藥品查詢沒有結果

Taiwan Health MCP 的藥品資料來自台灣食藥署 API，第一次啟動時需要同步資料（可能需要幾分鐘）。你可以查看日誌確認同步狀態：

```bash
docker-compose logs | grep "drug"
```

### Q：LOINC 檢驗項目不完整

內建的 30+ 常用台灣檢驗項目已涵蓋大多數健檢項目。如果需要完整 87,000+ 項的 LOINC 資料庫，需要從 LOINC 官網額外下載並整合（詳見 `docs/getting-started.md`）。

---

## 給開發者：擴充與客製化

如果你想在這個基礎上進一步開發，以下是幾個方向：

### 新增自定義工具

在 `src/server.py` 中使用 `@mcp.tool()` 裝飾器新增工具：

```python
@mcp.tool()
async def my_custom_medical_tool(query: str) -> str:
    """自定義醫療查詢工具"""
    # 你的邏輯
    return result
```

### 整合自己的資料庫

各 service 模組都使用 SQLite，你可以參考 `icd_service.py` 的結構，新增自己的資料來源：

```python
class MyCustomService:
    def __init__(self, data_dir: str):
        self.db_path = os.path.join(data_dir, "my_data.db")
        self._init_db()

    def _init_db(self):
        # 初始化資料庫結構
        ...
```

### 部署到雲端

使用 Docker 可以輕鬆部署到任何雲端平台：

```bash
# 建立正式環境映像檔
docker build -t taiwan-health-mcp:v1.1 .

# 推送到容器倉庫
docker push your-registry/taiwan-health-mcp:v1.1
```

---

## 結語：AI × 台灣醫療的可能性

Taiwan Health MCP 代表了一個重要的嘗試：讓 AI 真正理解台灣的醫療生態系統，而不只是套用歐美的資料和標準。

當一個護理師可以用自然語言查詢 ICD-10 碼，當一個病患可以用 AI 解讀自己的健檢報告，當一個開發者可以用對話方式生成 FHIR 資源——這不只是技術的進步，更是讓醫療知識更民主化、更易取得的一步。

這個專案目前仍在積極開發中，如果你發現任何問題或有改善建議，歡迎在 GitHub 上開 Issue 或提交 Pull Request。醫療 AI 的發展需要更多懂醫療、懂技術的人一起參與。

**讓我們一起用技術，讓台灣的醫療資料更容易被每個人理解和使用。**

---

## 資源連結

- **GitHub 倉庫**：[healthymind-tech/Taiwan-Health-MCP](https://github.com/healthymind-tech/Taiwan-Health-MCP)
- **完整文件**：查看 `docs/` 目錄
- **快速開始**：[docs/getting-started.md](getting-started.md)
- **系統架構**：[docs/architecture/system-architecture.md](architecture/system-architecture.md)
- **台灣 FHIR 核心實作指引**：[TWCore IG](https://twcore.mohw.gov.tw/ig/twcore/)
- **台灣 ICD-10 資料**：衛生福利部中央健康保險署
- **LOINC 官方資料**：[loinc.org](https://loinc.org)

---

> **免責聲明**：本文所有醫療資訊範例僅供教學用途。實際醫療決策必須由具備執照的醫療專業人員做出，AI 工具的輸出不能取代專業醫師、藥師或其他醫療人員的判斷。

---

*作者：療心智能（HealthyMind Tech）團隊*
*最後更新：2026 年 3 月*
*Taiwan Health MCP v1.1.0*
