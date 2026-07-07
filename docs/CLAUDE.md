# AStockLab + Claude Code 集成指南

本文档教你如何通过 Claude Code CLI 用自然语言驱动 AStockLab 回测引擎。

---

## 工作原理

```
你的自然语言指令
       │
       ▼
  Claude Code (理解意图)
       │
       ├─ "巨化股份" → 600160
       ├─ "缩量买入" → volume_shrink_bottom
       ├─ "最近5年" → --start 2021-01-01
       └─ "跟化工ETF比" → --benchmark 化工ETF
       │
       ▼
  python backtest/run.py --code 600160 ...
       │
       ▼
  本地回测 → 结果在终端展示
```

---

## 前置条件

1. 已完成数据部署 (见 README.md 快速开始)
2. 已安装 Claude Code CLI
3. 项目根目录下有 `CLAUDE.md` (本文件)

---

## 典型对话示例

### 单只股票回测

> **你:** 帮我回测一下巨化股份，缩量下跌企稳买入，放量大涨卖出，最近3年

Claude 会执行:
```bash
python backtest/run.py --code 600160 \
  --buy volume_shrink_bottom --sell volume_surge_top \
  --grid --start 2023-01-01
```

### 参数调整

> **你:** 缩量阈值改成40%试试

Claude 会执行:
```bash
python backtest/run.py --code 600160 \
  --buy volume_shrink_bottom --sell volume_surge_top \
  --buy-params '{"shrink_ratio":0.4,"vol_window":20}' \
  --sell-params '{"surge_ratio":2.0,"vol_window":20}' \
  --start 2023-01-01
```

### 切换信号类型

> **你:** 用 RSI 超卖买入 + 放量见顶卖出，回测万华化学

Claude 会执行:
```bash
python backtest/run.py --code 600309 \
  --buy rsi_oversold --sell volume_surge_top \
  --grid --start 2021-01-01
```

### 批量对比

> **你:** 把我持仓的5只票全部跑一遍，缩量买入+放量卖出

Claude 会执行:
```bash
python backtest/run.py --codes 601390,600887,600309,600160,601919 \
  --buy volume_shrink_bottom --sell volume_surge_top \
  --grid --start 2021-01-01
```

### 查看可用信号

> **你:** 有哪些信号可以用？

Claude 会执行:
```bash
python backtest/run.py --list
```

---

## 你的 Claude Code 不会做的事

- ❌ 不会把你的数据上传到任何 API
- ❌ 不会把你的持仓信息发送给第三方
- ✅ 所有计算在你的电脑上本地完成
- ✅ 回测结果只在终端中展示

---

## 自定义信号

在 `backtest/engine/signals.py` 中添加你自己的信号函数：

```python
def signal_my_custom(df, param1=0.5, window=20):
    """我的自定义信号"""
    condition = df['close'].rolling(window).mean() > df['close'] * param1
    return condition.astype(int)
```

然后把函数注册到 `BUY_SIGNALS` 或 `SELL_SIGNALS` 字典中，就可以用 `--buy my_custom` 调用了。
