# Agile 使用者故事與驗收檢查（本地草稿）

來源：2026-10-25 起檢視 Jira [Mini moodle backlog](https://jiangguancih42173217amy.atlassian.net/jira/software/projects/MM/boards/2/backlog)。2026-10-26 使用者授權處理需求歧義，MM-2、MM-9、MM-3 描述已在 Jira 更新；故事狀態、估點與 Sprint 仍以 Jira 為準。團隊正式審閱仍待完成。

| Epic | Story | 目前目標 | 本地對應 |
| --- | --- | --- | --- |
| MM-5 登入 | [MM-1](https://jiangguancih42173217amy.atlassian.net/browse/MM-1) | 教師與學生以有效帳密登入，依角色限制功能，錯誤帳密提示 | `app/routes/auth.py` |
| 待 PO 確認 | 使用者註冊（Jira 編號待 PO 確認） | 新使用者選擇學生或教師身分註冊，驗證必填欄位、名稱唯一性、確認密碼及 6–20 位且含英文字母與數字的密碼，成功後可登入 | `app/routes/auth.py` |
| MM-6 課程 | [MM-2](https://jiangguancih42173217amy.atlassian.net/browse/MM-2) | 教師建立課程：名稱、描述、非空名稱、清單顯示、2 大寫字母 + 7 數字課碼 | `app/routes/courses.py` |
| MM-6 課程 | [MM-9](https://jiangguancih42173217amy.atlassian.net/browse/MM-9) | 學生輸入課碼後加入並查看課程內容 | `app/routes/courses.py` |
| MM-7 公告 | [MM-3](https://jiangguancih42173217amy.atlassian.net/browse/MM-3) | 該課教師發布及修改公告，學生可查看但不能修改 | `app/routes/announcements.py` |
| MM-8 留言 | [MM-4](https://jiangguancih42173217amy.atlassian.net/browse/MM-4) | 課程成員留言、查看發言者與內容，禁止空白留言 | `app/routes/messages.py` |
| 作業 | 建立作業 | 該課教師建立作業：標題與截止時間必填、截止時間不可早於現在，已加入的學生可查看，學生不可建立 | `app/routes/assignments.py` |
| 作業 | 繳交作業 | 已加入的學生在截止前上傳 pdf、docx、zip、txt 檔案（上限 10 MB），可重新繳交且只保留最新一次，只能看到自己的繳交 | `app/routes/assignments.py` |
| 作業 | 批改作業 | 該課教師查看每位學生的繳交狀態與時間、下載最新一次繳交的檔案，輸入成績（0–100 的整數）及文字回饋，狀態顯示待批改或已批改，未繳交者不可批改，學生只能看到自己的成績與回饋 | `app/routes/assignments.py` |
| 作業 | 修改與刪除作業 | 該課教師修改作業標題、說明及截止時間，變更截止時間時不可早於現在，已繳交的檔案與成績保留，延長截止時間後重新開放繳交，刪除前需再次確認，並一併刪除該作業的繳交檔案、成績及回饋，學生不可修改或刪除 | `app/routes/assignments.py` |

## 已處理的需求歧義與仍待團隊核對的範圍

1. **MM-2 描述貼錯**：已在 Jira 將誤貼的公告敘述改為建課目標，保留原有驗收條件。
2. **MM-9 驗收條件不足**：已在 Jira 補上不存在課碼提示、重複加入，以及未加入者不可看課程內容；本地原型與測試涵蓋這三項。
3. **MM-1 帳號來源已處理**：由註冊 story 提供學生與教師帳號註冊流程，也保留本機管理指令建立帳號。註冊 story 的 Jira 編號待 PO 確認。
4. **MM-3 的「修改」範圍**：已在 Jira 補上「該課教師可修改標題與內容」，本地原型也已實作並測試；不含刪除及版本歷史。
5. **Sprint 證據尚未形成**：檢視時五個 Story 都在 backlog，無故事點、受託人或 Sprint。估點與承諾應由團隊決定，不能用 AI 的數值直接代替。
6. **使用者名稱大小寫待 PO 確認**：目前區分大小寫，`Alice` 與 `alice` 可同時註冊並分別登入，是否改為不區分大小寫仍待 PO 決定。
7. **教師註冊政策待 PO 確認**：目前任何新使用者都可自行選擇教師身分註冊，教師只能管理自己建立的課程。是否增加教師審核流程仍待 PO 決定。
8. **批改規則待 PO 確認**：目前成績為 0–100 的整數，文字回饋可留空。學生重新繳交後，原本的成績與回饋不再顯示，狀態回到待批改。

## 本地驗收結果與限制

`python -m unittest discover -s tests -v` 的整合測試涵蓋各故事的主要成功與拒絕路徑。這是本地原型驗證，**不代表** Product Owner 已接受故事，也不代表 Jira 已進入進行中或完成。
