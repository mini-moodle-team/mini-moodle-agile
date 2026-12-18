# US-05 與 US-07 的 test-first 紀錄

## 起點與來源

- 日期：2026-12-17
- 目前交付分支：`test-first`
- RED 原始分支：`feature/user-sign-up-page`
- 基底：`dddb884cf93edd3e644ec249735f6e4b634904a8`
- 功能規格：本次對話中使用者提供的 US-05 註冊 11 項及 US-07 課程成員 10 項驗收條件。US 編號沿用對話名稱，不自行指定 Jira 編號
- 流程依據：`Final_Project_2026.pdf` 第 3、4、7、8 頁
- 作者：Codex（GPT-6），屬 AI 撰寫測試
- 狀態：姜冠慈於 2026-12-17 條件式接受測試，已核對排序限制移除。初輪 GREEN 共 24 項通過，對齊核准實作版本後共 26 項通過，同步 main 到 test-first 後共 67 項通過，尚未合併進 main

原本功能已在其他分支完成過。本次從使用者指定回復的雛型建立新紀錄，不能回填成原始開發的 test-first 歷史。

## 驗收條件對照

### US-05 使用者註冊

對應檔案：`tests/agent/test_registration.py`

| AC | 驗收內容 | 測試方法 |
| --- | --- | --- |
| 1 | 首頁及登入頁提供註冊入口 | `test_ac01_home_and_login_have_registration_entry` |
| 2 | 使用者名稱、密碼、確認密碼及身分欄位 | `test_ac02_ac03_form_has_fields_csrf_and_only_two_roles` |
| 3 | 表單僅提供學生與教師 | `test_ac02_ac03_form_has_fields_csrf_and_only_two_roles` |
| 4 | 缺漏、空字串及純空白不得註冊，顯示錯誤 | `test_ac04_missing_empty_and_whitespace_fields_are_rejected` |
| 5 | 重複名稱不得註冊且不覆寫原帳號 | `test_ac05_duplicate_username_is_rejected_without_overwriting_user` |
| 6 | 密碼與確認密碼一致 | `test_ac06_confirmation_must_match` |
| 7 | 6–20 位且至少含一個英文字母及數字 | `test_ac07_invalid_passwords_are_rejected_on_backend`、`test_ac07_password_boundaries_are_accepted` |
| 8 | 建立對應學生或教師帳號並顯示成功訊息 | `test_ac08_ac09_both_roles_can_register_and_login` |
| 9 | 新帳號可登入並取得對應角色權限 | `test_ac08_ac09_both_roles_can_register_and_login` |
| 10 | 後端拒絕竄改的角色，包含 `admin` 與 `teacher ` | `test_ac10_tampered_roles_are_rejected_on_backend` |
| 11 | 以可驗證且具 salt 的密碼雜湊儲存 | `test_ac11_passwords_are_salted_hashes_and_support_login_verification` |
| 額外安全條件 | 註冊表單包含 CSRF token，缺少或無效 token 不得建立帳號 | `test_ac02_ac03_form_has_fields_csrf_and_only_two_roles`、`test_security_missing_or_invalid_csrf_is_rejected` |

### US-07 課程成員

對應檔案：`tests/agent/test_course_members.py`

| AC | 驗收內容 | 測試方法 |
| --- | --- | --- |
| 1 | 每門課提供成員入口及頁面 | `test_ac01_ac03_ac04_each_course_lists_its_creator_as_teacher` |
| 2 | 教師與已加入學生可查看 | `test_ac02_ac05_student_appears_immediately_after_join` |
| 3 | 顯示使用者名稱及教師／學生身分 | `test_ac01_ac03_ac04_each_course_lists_its_creator_as_teacher`、`test_ac02_ac05_student_appears_immediately_after_join` |
| 4 | 建課教師自動列為教師成員 | `test_ac01_ac03_ac04_each_course_lists_its_creator_as_teacher` |
| 5 | 有效課碼加入後出現在名單 | `test_ac02_ac05_student_appears_immediately_after_join` |
| 6 | 教師看到所有已加入學生 | `test_ac06_ac07_teacher_and_students_see_all_course_members` |
| 7 | 學生看到教師及其他已加入學生 | `test_ac06_ac07_teacher_and_students_see_all_course_members` |
| 8 | 未加入學生不得查看 | `test_ac08_ac10_outsiders_and_other_teachers_are_denied` |
| 9 | 不混入其他課程成員 | `test_ac09_other_course_members_do_not_leak` |
| 10 | 未負責課程的教師不得查看 | `test_ac08_ac10_outsiders_and_other_teachers_are_denied` |
| 額外邊界 | 未登入、不存在課程、錯誤課碼、重複加入 | `test_security_login_required_and_nonexistent_course`、`test_invalid_code_and_repeat_join_do_not_add_extra_members` |

使用隔離 SQLite 與真實 Flask HTTP 請求驗證，沒有預設已存在的註冊服務。成員測試透過既有建課及課碼加入流程準備資料，和註冊 story 相互獨立。名單不要求特定排序。

## 執行指令

```powershell
python -m unittest tests.test_app -v
python -m unittest tests.agent.test_registration -v
python -m unittest tests.agent.test_course_members -v
python -m unittest discover -s tests -v
```

## RED 結果

實際輸出保留於 `baseline.txt`、`registration_red.txt`、`course_members_red.txt`、`all_red.txt`。執行時間、結束碼、來源與測試雜湊放在 `evidence.json`。

| 範圍 | 測試方法數 | 通過 | 失敗 | 執行錯誤 | 結束碼 |
| --- | --- | --- | --- | --- | --- |
| 原有基線 | 6 | 6 | 0 | 0 | 0 |
| US-05 註冊 | 11 | 2 | 9 | 0 | 1 |
| US-07 成員 | 7 | 2 | 5 | 0 | 1 |
| 全部 | 24 | 10 | 14 | 0 | 1 |

原始 unittest 輸出計入各個 `subTest`，註冊有 33 個失敗結果、成員有 11 個，合計 44 個。上表則以測試方法計數。`draft1/` 保存草稿初版輸出及成員測試快照，修訂理由為移除未要求的名單排序限制。

RED 執行時，註冊雛型尚未接受有效 CSRF 的 POST，回應 405，表單也缺少 CSRF 隱藏欄位。成員雛型仍顯示空表格，因此成員內容斷言失敗。既有登入、課程權限及 CSRF 邊界已有部分測試通過，不要求所有新增測試都必須失敗。

## 人工審閱與後續證據

| 項目 | 狀態 |
| --- | --- |
| 審閱人 | 姜冠慈，2026-12-17 |
| 測試是否符合驗收條件 | 人工確認涵蓋驗收條件、正常操作、異常輸入及邊界情境 |
| 接受／拒絕及原因 | 部分接受 Conditional Approval，條件為移除原需求未指定的名單排序限制，已核對符合 |
| RED 提交 | `e6aa4f3`，先於本輪功能實作 |
| 審閱提交 | `c5e206a`，先於功能實作保存具名審閱原文與條件核對 |
| GREEN 提交與輸出 | 註冊 `2e68428`，成員保存於本輪 `feat: implement course members against reviewed acceptance tests` 提交，輸出見下方 |
| 核心模組 coverage 與 mutation score | 尚未量測 |
| PR、review 與 PO 接受 | 尚未進行本輪流程 |

人類審閱通過後，以 `evidence.json` 的 `test_sha256_lf` 核對測試內容。實作只修改功能程式，不透過改測試取得通過。如規格需要調整，另留審閱與版本紀錄。

具名審閱原文及條件核對保留於 `human_review.md`。

## GREEN 結果

| 範圍 | 測試方法數 | 通過 | 失敗 | 證據 |
| --- | --- | --- | --- | --- |
| US-05 註冊 | 11 | 11 | 0 | `registration_green.txt` |
| 註冊實作後的原有基線 | 6 | 6 | 0 | `baseline_after_registration.txt` |
| US-07 成員 | 7 | 7 | 0 | `course_members_green.txt` |
| 全部 | 24 | 24 | 0 | `all_green.txt` |

執行命令、時間、結束碼、人工審閱與雜湊核對結果放在 `green_evidence.json`。`evidence.json` 保留 RED 當時的快照，不覆寫其中的歷史審閱狀態。

初輪 GREEN 的所有 `tests/agent/*.py` SHA-256 與 RED 紀錄相符，當時原有 `tests/test_app.py` 也未修改。條件式接受的名單排序問題未重新引入測試，尚未建立本輪 PR 或合併。

## 核准實作版本核對

在核對提交 `182c33d` 時，整個 `app/` 與 `7051f71` 的 Git 內容完全相同。該提交包含成員分支 `b870e28`，保留已核准的登入用語、成員查詢排序及原有作業功能背景程式。

該階段的 `tests/agent/` 與 RED 提交完全相同。既有整合測試 `tests/test_app.py` 原樣取自 `7051f71`，包含該版的登入文案及兩項作業測試，沒有自行改寫斷言。

| 範圍 | 方法數 | 通過 | 失敗 |
| --- | --- | --- | --- |
| 已審閱的註冊測試 | 11 | 11 | 0 |
| 已審閱的成員測試 | 7 | 7 | 0 |
| 核准版既有整合測試 | 8 | 8 | 0 |
| 合計 | 26 | 26 | 0 |

本次核對結果放在 `approved_implementation_verification.json`，完整輸出為 `approved_implementation_tests.txt`。先前 RED 與初輪 GREEN 輸出保留為各階段快照。

## 同步 main 後的交付狀態

交付分支為 `test-first`，提交 `68cec42` 將 main 的 `b13fbe1` 同步到測試分支並處理衝突。功能程式、設定與 main 既有測試均採用 main 原版，只保留新增測試及既有開發紀錄，沒有將 test-first 合併進 main。

| 範圍 | 方法數 | 通過 | 失敗 |
| --- | --- | --- | --- |
| main 既有測試 | 49 | 49 | 0 |
| 本輪 AI 驗收測試 | 18 | 18 | 0 |
| 合計 | 67 | 67 | 0 |

輸出保留於 `main_sync_tests.txt`，版本與程式樹比對結果保留於 `main_sync_verification.json`。RED 時期的 `evidence.json` 與草稿快照保留當時分支名稱，不改寫歷史紀錄。

本輪提示與回覆摘要存於 `conversation.md`，實際公開對話附於 `transcript_2026-12-17_2026-12-18.md`，訊息與來源資料另存同名 JSON。逐字稿保留使用者訊息、Codex 進度及結果回覆與 story 截圖，先前要求不記錄的回合以省略標記呈現，不將摘要或有省略的對話稱為未刪節完整紀錄。
