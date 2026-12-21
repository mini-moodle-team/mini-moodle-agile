# 人工重構驗證：Extract Function

日期：2026-12-20

使用者將 `register()` 內的密碼格式判斷抽成 `is_valid_password(password)`。本次由 AI 檢查差異與執行測試，沒有修改使用者的功能程式或測試。

## 版本與證據

- 重構前基底：`797f562`
- 人工變更差異：`manual_change.diff`
- 重構後程式雜湊及執行資訊：`verification.json`
- 完整測試輸出：`test_output.txt`
- 重構前的既有通過證據：`../../test_first/2026-12-17/main_sync_tests.txt` 與 `main_sync_verification.json`。已核對目前 HEAD 的原始程式樹及測試樹與該驗證版本一致

## 執行指令

```powershell
python -m unittest tests.agent.test_registration tests.test_registration -v
python -m unittest discover -s tests -v
```

## 結果

| 範圍 | 結果 |
| --- | --- |
| 註冊相關測試 | 20 項全部通過 |
| 完整測試 | 67 項全部通過 |
| 原密碼規則的差異比對 | 13 組固定案例及 1,000 組固定種子的輸入，布林判斷均一致 |
| 已審閱測試 | SHA-256 與 RED 紀錄一致，沒有修改 |
| 功能程式 | 驗證期間保持使用者的手動變更原樣 |

固定案例包含密碼長度上下界、缺少英文字母或數字、符號、中文、全形數字與空白。差異比對直接使用基底版本的原密碼判斷式，與目前函式的布林結果比較。

## 觀察

有效密碼時，`is_valid_password()` 目前回傳最後一次 `re.search()` 的 `re.Match`。現有路由只使用其真假值，和原判斷式的行為相同。若要讓這個函式固定回傳 `True` 或 `False`，可將回傳式包在 `bool(...)` 中，本次未代為修改。

本次驗證支持目前註冊流程的行為相容性。人工重構的差異與測試結果已保存，功能 diff 的人工審查與接受結果尚待補充。
