# The Ferryman — Twilio Voice AI Hackathon starter

死線 2027-01-26 09:00 HKT（US$30,000／10 獎，Track 2 Voice-First NPC）。
概念同開工閘見 `../twilio-voice-spike-20261230-0700.md`。

## 而家有乜（2026-12-30 08:00 輪本地完成）
- `ferryman.py`：純 stdlib 狀態機。來電者同 Qynari 船夫對話，三個選擇
  （cargo：name/debt/secret → lantern：lit/dark → fare：back/on），
  12 個結局各有 ticket stamp；fallback 唔跳 state；`ticket()` 出 SMS
  摘要用嘅 dict（虛構世界、零個人資料）。
- Conversation Relay adapter：`relay_reply()` 將 relay websocket
  setup/prompt 訊息映射做 text frames；`twiml(ws_url)` 出 TwiML
  （無錄音 directive，預設唔錄音）。
- `test_ferryman.py`：25 組全過，含 12 結局全可達、fallback、空輸入、
  結局後輸入、relay frames、TwiML。
- 2026-12-30 09:00 輪加：雙語切換（CJK 輸入自動轉廣東話問法 +
  中文選擇關鍵字行同一狀態機）、自由提問（邊個/邊度/幾錢/係咪 AI，
  誠實答 hackathon 虛構，唔跳 state）、渡口班次工具（明標 fictional）。
- `PROMO-FORM-DRAFT.md`：promo code 表預填草稿 + 01-05 交表 checklist。

## 未做（唔好當已完成）
- 未開 Twilio 帳號、未拎號碼、未部署 websocket server、未真打通電話。
- promo code 表要 2027-01-05 後先交（12-23 至 01-04 唔派 code），
  表死線 2027-01-22 12:00 PT。
- promo 升級係咪強制綁卡官方未明示；要綁 Mason 金融卡即停等決定，
  唔超出 HK$50 額度。
- LLM 自由對話層已接 server（2026-12-30 18:00 輪）：只答唔匹配選擇嘅
  自由提問、唔可以推進 state（snapshot 還原+17 組測試）；但未注入
  provider key、未部署、未真通話驗證，冇 key 時自動 scripted fallback。

## 下一步
1. 01-05 後交 promo code 表（越早越好，先到先得）。
2. Google 登入開 trial（唔綁卡；要綁即停）。
3. Websocket server 部署公開 URL + 號碼配置，真打通一次。
4. LLM 層 + 雙語問候 + SMS ticket。
5. <3 分鐘 demo 片（重用 Qynari 畫面 + 真通話錄屏）+ Devpost 文案。
