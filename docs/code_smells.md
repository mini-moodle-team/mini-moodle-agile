# Code Smells 檢查紀錄

檢查日期：2026-12-20

程式版本：`797f562`，本次僅檢查與整理文件

## CS-01 Long Method（過長函式）

位置：`app/routes/auth.py:50` 的 `register()`，第 50–85 行

同一函式同時處理登入狀態、HTTP 表單取值、必填與角色驗證、確認密碼及密碼規則、建立帳號、資料庫例外、訊息與重新導向。驗證規則與 HTTP 回應交錯，調整其中一項時需要一起閱讀其他流程，也使驗證規則難以獨立測試。

建議重構：**Extract Function**，將純驗證邏輯抽成 `validate_registration(...)`，由路由保留表單處理與回應。保留既有驗證順序、錯誤訊息及狀態碼。

可由 `tests/agent/test_registration.py` 與 `tests/test_registration.py` 驗證重構前後行為。

## CS-02 Duplicated Code（重複程式碼）

位置：

- `app/routes/courses.py:51`、`app/routes/courses.py:60`
- `app/routes/announcements.py:14`、`app/routes/announcements.py:32`
- `app/routes/messages.py:14`
- `app/routes/assignments.py:21`、`app/routes/assignments.py:36`

多個路由反覆執行 `accessible_course(course_id, g.user)`，再判斷 `None` 並 `abort(404)`。雖然 SQL 已集中於 `accessible_course()`，取得可存取課程或拒絕請求的規則仍散在各處，後續改變拒絕行為時容易漏改。

建議重構：**Extract Function**，在路由層抽出 `require_accessible_course(course_id)`，統一取得課程或回傳 404。既有 `login_required`、`teacher_required` 的執行順序與 403／404 行為需維持一致。

可由 `tests/agent/test_course_members.py`、`tests/test_app.py`、`tests/test_grading.py` 及 `tests/test_assignment_management.py` 驗證角色與課程隔離。

## CS-03 Divergent Change（發散式變更）

位置：`app/models.py`

- `create_user()`：第 96 行，帳號驗證與儲存
- `assignment_fields()`：第 138 行，作業欄位與截止時間規則
- `delete_assignment()`：第 184 行，同時刪除資料庫紀錄與磁碟檔案
- `grade_submission()`：第 242 行，成績範圍與繳交版本檢查
- `submit_assignment()`：第 268 行，檔案驗證、實體儲存、資料庫更新與舊檔清理

帳號規則、作業期限、評分規則及檔案儲存方式等不同原因都會修改同一模組。尤其檔案 I/O 與資料庫交易放在一起，修改儲存位置或清理方式時，也必須留意繳交與評分資料的一致性。

建議重構：**Move Function**，先把檔案讀寫與刪除移到獨立的儲存模組，再視需要分離帳號、作業與評分的資料存取。保留原有交易、失敗清理及外部呼叫介面。

可由 `tests/test_app.py`、`tests/test_grading.py` 及 `tests/test_assignment_management.py` 驗證上傳、重新繳交、評分與刪除作業的行為。

## 重構安排

建議先選 CS-01 做人工重構，再選 CS-02 做 AI 重構，分別保存 diff 與重構前後的通過結果。CS-03 涉及資料庫與檔案副作用，可留待較完整的回歸驗證後處理。

## 2026-12-20 後續處理

| 項目 | 執行方式與結果 |
| --- | --- |
| CS-01 | 使用者手動抽出 `is_valid_password()`，20 項註冊測試與完整 67 項測試通過，見 `refactoring/manual_password_validation/` |
| CS-02 | AI 以 Extract Function 抽出 `require_accessible_course()`，原有 67 項測試通過 |
| CS-03 | AI 以 Extract Function + Move Function 分離檔案儲存職責至 `app/storage.py`，補充 7 項回歸測試後共 74 項通過，其他領域的資料存取仍保留於 `models.py` |

兩項 AI 重構的差異與證據見 `refactoring/ai_access_storage/`，原有測試與人工重構未改動，尚待人工審閱。
