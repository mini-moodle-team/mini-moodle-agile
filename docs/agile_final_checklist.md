# Agile 組期末工作清單

來源：`Final_Project_2026.pdf` 第 3、4、7、8、9 頁。以下將作業要求轉成待辦，交付分支為 `test-first`，RED 起點為 `feature/user-sign-up-page` 的雛型。

## 接下來的工作

| 順序 | 作業要求 | 要留下的證據 | PDF 頁碼 |
| --- | --- | --- | --- |
| 1 | 沿用期中題目、組員與 Git repository，在 Jira 或 GitHub Projects 執行 Sprint | 看板、Sprint 目標、故事與驗收條件 | 7 |
| 2 | 先依 story 寫失敗測試，由人類撰寫或審閱 | 驗收條件對照表、RED 執行輸出、具名審閱結果 | 3、4 |
| 3 | 在功能分支實作至測試通過，實作階段不得修改或刪除已審閱測試來取得通過 | 測試先於實作的提交、GREEN 輸出與程式差異 | 4 |
| 4 | 每個 story 經小型 PR、人工審查與人工合併，PO 在驗收測試通過且人類看過 diff 後接受 | story → tests → PR → review → merge 的連結、具名 reviewer、PO 接受紀錄與 CI 結果 | 3、4、5、7 |
| 5 | 核心模組同時報告 coverage 與 mutation score | 工具、版本、執行指令、結果、未偵測到的變異及分析 | 4、7 |
| 6 | 比較人工撰寫與 AI 撰寫測試的 coverage 及 mutation score，兩種測試分檔 | 各組測試檔與各自的量測結果。AI 起草後由人類修改的測試仍歸 AI 撰寫 | 8 |
| 7 | 辨識至少 3 個 code smells，至少做一次人工／IDE 重構與一次 AI 重構，指出重構名稱 | smell 與程式位置、重構前後 diff、Ch.9 重構名稱、前後皆通過的測試結果 | 4、7、8 |
| 8 | 用展示說明 Agile 流程與重構 | 看板上的故事、測試、PR、review、merge，以及重構前後的現場或錄影示範 | 8 |
| 9 | 用證據比較各方法與 AI 影響 | 各階段 AI 做了什麼、誰審閱、拒絕什麼及原因，agent PR 的開啟／合併／拒絕數及常見拒絕原因 | 8 |
| 10 | 和團隊整理最終繳交物 | 程式、Word 詳細報告、PPT、組員分工表、Git repository 連結、一頁 AI Usage Log、每個 agent PR 的 prompts 與對話逐字紀錄附錄 | 9 |
| 11 | 壓縮並上傳 Moodle，組員能說明報告與程式 | `Team Name_FinalProject.zip` 與可由助教存取的 Git 歷史 | 9 |

一頁 AI Usage Log 須包含工具／模型、要求、人工接受或拒絕及原因、一次 AI 出錯案例，以及實際節省或增加的時間。PDF 沒有指定 coverage 或 mutation score 的最低百分比。

Waterfall 組的 SDS、STS 與 SRS 追溯屬同一份作業的另一部分，由團隊另行整合。Optional AI-agent method 為加分項目，依第 6 頁另行規劃。

## 本次已準備的部分

- 以使用者先前提供的 US-05 註冊與 US-07 課程成員驗收條件，新增 `tests/agent/test_registration.py` 與 `tests/agent/test_course_members.py`
- AI 測試與共用 fixture 放在 `tests/agent/`。既有 `tests/test_app.py` 保留原狀，尚無本次可認定為人工獨立撰寫的對照測試
- RED 證據、驗收條件對照與審閱欄位放在 `docs/test_first/2026-12-17/`
- 姜冠慈於 2026-12-17 條件式接受測試，條件為移除未指定的名單排序限制，已核對符合
- 人工審閱後完成兩個 story 的 GREEN，24 項測試通過，所有已審閱測試保持不變。mutation、重構、本輪 PR、功能 diff 審閱與 PO 驗收仍待後續執行
- 對齊核准實作版本後共 26 項通過，再同步 main 至 `test-first` 並解決衝突後共 67 項通過，分支已推送，尚未合併進 main

## 建議實作次序

1. 確認註冊與成員 story 的範圍及測試，填入實際審閱人與結果
2. 先完成 US-05 的 GREEN，再提出獨立 PR
3. 再完成 US-07 的 GREEN，提出另一個 PR
4. 測量核心模組與兩種作者測試的品質，依結果補測試
5. 在測試通過的基礎上記錄 smells，分別完成人工與 AI 的具名重構
6. 補齊看板、review、PO 接受、人工合併、比較數據與展示資料

這次是在已曾完成過功能、再回復到雛型的分支上重做流程。這份 RED 紀錄描述本輪重新實作的起點，不作為原始開發採用 test-first 的證明。
