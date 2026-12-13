# herdr-collab

在同一台機器用 [herdr](https://herdr.dev) 開 2-3 個 peer coding agent session，
互相挑錯、分工「實作 vs 獨立驗證」的協作 skill。核心理念：**peer session 沒有共享錨定，
能真正挑錯；subagent 繼承派工者的 frame，挑不了。**

Run 2-3 peer coding-agent sessions in [herdr](https://herdr.dev) panes on one machine,
splitting work into implementer vs. adversarial verifier who redo each other's analysis
with independent methods. Peers hold no shared anchoring, so they can genuinely
challenge each other — subagents inherit the dispatcher's frame and cannot.

也支援 Rex。`HERDR_COLLAB_MUX=herdr` 或 `HERDR_COLLAB_MUX=rex` 可指定後端；未指定時，`HERDR_ENV=1` 優先用 herdr，否則 `REX_BLOCK` 非空用 Rex，其餘用 herdr。`bootstrap.py --mux herdr|rex` 可覆寫本次 bootstrap 的選擇。

## 安裝 Install

```bash
git clone https://github.com/fredchu/herdr-collab ~/dev/herdr-collab
# Claude Code
ln -s ~/dev/herdr-collab ~/.claude/skills/herdr-collab
# pi（尊重 PI_CODING_AGENT_DIR，未設則預設 ~/.pi/agent）
ln -s ~/dev/herdr-collab "${PI_CODING_AGENT_DIR:-$HOME/.pi/agent}/skills/herdr-collab"
```

裝完**重開 session 最可靠**；Claude Code 亦可試 `/reload-plugins`。

## 需求 Requirements

- herdr（session 需在 herdr 內執行，`HERDR_ENV=1`）
- 一個 coding agent CLI（預設 `claude`；`codex`、`pi` 皆可）
- Python 3（bootstrap 腳本，stdlib only）
- 注意：pi 若慣用 `--no-skills`/`-ns` 啟動，skill 不會載入

## 客製化 Configuration

| env | default | 說明 |
|---|---|---|
| `HERDR_COLLAB_DIR` | `~/.claude/collab` | 共用工作目錄根（briefing、findings 檔都放這） |
| `HERDR_COLLAB_AGENT_CLI` | `claude --dangerously-skip-permissions` | 在新 pane 起 peer 的預設指令（peer pane 沒人盯著，權限確認框＝假死，故預設 bypass；換 CLI 請自帶等效旗標） |

skill 本身不含任何個人路徑；briefing 骨架的任務內容、檔案所有權、
額度/鎖規則都在啟動時由發起 session 填入。

## 使用 Usage

對你的 agent 說：**「開 herdr 協作：<任務描述>」**（可加人數／角色，例如
「三個，第三個當意圖守門人」）。agent 會照 `SKILL.md` 走七步流程：
判準 → 決定人數/角色/**每席模型**（驗證者檔位 ≥ 實作者）→ bootstrap（腳本建目錄＋
briefing 骨架，`--clis` 記錄每席啟動指令）→ 開 pane → 迭代（換口徑複驗、判活、
掛叫醒把手）→ 意圖 gate → 一支筆收尾（逐席處置）→ 互評。

跨席訊息一律走 `scripts/say.sh`，送出前自動跑 `scripts/lint_wait_claim.py`：
擋沒掛把手的「等」、擋 `--until idle`（對 peer pane 永不醒）、認 pane id 當把手。
語料在 `references/lint-wait-claim-corpus.tsv`，改 lint 必跑全語料回歸。

方法論與六種已知失效模式（含「共識≠用戶意圖」——這套模式特有的最大陷阱，
以及「沒消息當死掉」）：`references/playbook.md`。判活五態對照表在 `SKILL.md` §3.5。

## 測試 Tests

```bash
python3 -m pytest -q   # bootstrap 骨架＋lint 語料回歸
```

## License

MIT
