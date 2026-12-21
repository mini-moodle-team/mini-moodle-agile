# AI 重構紀錄：課程存取與檔案儲存

日期：2026-12-20

基底：`797f562`，保留使用者未提交的 `auth.py` 人工重構

工作分支：`codex/refactor-access-storage`

## CS-02：Extract Function

將七處重複的「取得可存取課程，否則回傳 404」抽成 `app/routes/course_access.py` 的 `require_accessible_course()`。課程、公告、留言與作業路由共用同一個檢查，原有登入與教師 decorators 保持原順序。

`assignments.member_assignment()` 仍先確認課程，再確認作業屬於該課程。既有 403／404、跨課程隔離與教師／學生限制保持原樣。

差異保留於 `course_access.diff`，此階段完整 67 項測試通過，輸出為 `course_access_tests.txt`。

## CS-03：Extract Function + Move Function

將檔名處理、格式與大小驗證、產生儲存檔名、寫入與刪除檔案移到 `app/storage.py`。該模組使用傳入的資料夾與限制，不依賴 Flask request 或資料庫。

`models.py` 保留截止時間、繳交資料、評分及資料庫交易。公開的 `upload_limit_message()` 仍可由原有呼叫端使用，內部委派給儲存模組。

保留的副作用順序：

- 上傳前先檢查截止時間，再驗證與存檔
- 繳交資料寫入失敗時，清理本次新檔並重新拋出例外
- 重新繳交成功後，才移除先前檔案，先前檔案已不存在時容許繼續
- 刪除作業先提交資料庫刪除，再移除實體檔案，其他檔案系統錯誤仍向外傳遞

差異保留於 `storage.diff`。本次完成檔案儲存職責的分離，帳號、作業及評分資料存取仍保留於 `models.py`，尚未全面拆成各領域模組。

新增 `tests/agent/test_storage_refactor.py` 的 7 項 AI 回歸測試，涵蓋檔名與內容、檔案格式、大小邊界與 stream 位置、缺失檔案與權限錯誤、資料庫寫入失敗的新舊檔案狀態，以及刪除時的資料庫提交順序。這些是本輪補充測試，並非人類撰寫或原 RED 階段已審閱的測試。

## 執行指令

```powershell
python -m unittest tests.agent.test_storage_refactor -v
python -m unittest discover -s tests -v
```

## 結果與證據

| 階段 | 結果 | 證據 |
| --- | --- | --- |
| 重構前 | 67 項通過 | `../manual_password_validation/test_output.txt` |
| 課程存取抽取後 | 67 項通過 | `course_access_tests.txt` |
| 儲存模組補充回歸 | 7 項通過 | `storage_targeted_tests.txt` |
| 兩項重構完成後 | 74 項通過 | `final_all_tests.txt` |

`verification.json` 保留各階段時間、結束碼、程式與測試雜湊。原有測試及使用者的 `auth.py` 均未更動，沒有新增套件或修改資料庫 schema。

本輪功能與新增測試尚待人工審閱，目前未提交、推送或合併。使用者可將人工重構與 AI 重構分別提交。
