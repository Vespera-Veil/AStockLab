# AStockLab — A股全市场离线回测平台

> "卖在人声鼎沸时，买在无人问津处" —— 这个想法到底有没有用？
> **AStockLab 帮你用 20 年全市场数据跑出答案。**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://python.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED)](https://docker.com)

---

## 💡 一句话说清楚

你有一堆模糊的投资想法——"缩量买入"、"金叉上车"、"RSI超卖抄底"——**AStockLab 让你用自然语言描述想法，AI 驱动本地回测引擎，跑出真金白银的答案。**

不花钱、不上传数据、不需要会写代码。

---

## 🎯 为什么做这个

GitHub 上有几百个量化回测框架，但它们都是给程序员用的。你需要写 Python、配参数、调 API。

**AStockLab 不一样：**

| | 传统回测框架 | AStockLab |
|---|---|---|
| 使用方式 | 写代码 / Web UI | **自然语言对话** (Claude Code) |
| 数据获取 | 调用API (花钱/限流) | **NAS Docker 离线下载** (免费无限) |
| 策略定义 | 硬编码 | **A/B/C 信号模板 + 参数网格** |
| 目标用户 | 量化程序员 | **会用聊天工具的个人投资者** |

---

## 🏗️ 架构一览

```
你: "帮我回测巨化股份，缩量买入+放量卖出"
         │
         ▼
   Claude Code (AI 对话)
         │
         ▼
   backtest/run.py ──→ signals.py ──→ runner.py
         │                 │              │
         │            A类 量价信号      参数网格扫描
         │            B类 趋势信号      批量回测
         │            C类 极端值信号    32组参数一次跑完
         │
         ▼
   NAS 上的 Parquet 数据 (通过 SMB 读取)
         8,800+ 只A股, 1999-至今, 每日自动更新
```

---

## 📦 项目结构

```
AStockLab/
├── backtest/                     # 回测引擎
│   ├── data/reader.py            #   数据读取器 (NAS→DataFrame)
│   ├── engine/
│   │   ├── signals.py            #   7买入+7卖出信号 (A/B/C三类)
│   │   ├── strategy.py           #   backtrader Strategy 子类
│   │   └── runner.py             #   批量回测 + 参数网格
│   ├── report/
│   │   ├── metrics.py            #   绩效指标计算
│   │   ├── charts.py             #   收益曲线 + 买卖点
│   │   └── heatmap.py            #   参数热力图
│   ├── run.py                    #   CLI 入口
│   └── validate.py               #   快速验证脚本
├── docker/stock-updater/         # Docker 数据管道
│   ├── docker-compose.yml        #   一键部署
│   ├── Dockerfile
│   └── scripts/
│       ├── scheduler.py          #   调度器 (每天15:30自动更新)
│       ├── download_full.py      #   全量下载 (~8800只, 一次)
│       └── update_daily.py       #   每日增量更新
├── docs/CLAUDE.md                # Claude Code 集成说明
└── requirements.txt
```

---

## 🚀 快速开始

### 1. 部署数据管道 (Docker)

```bash
# 在 NAS/服务器上
cd docker/stock-updater
docker compose up -d
```

首次启动自动下载 1999 年至今的全市场数据（约 10GB Parquet），之后每天 15:30 自动增量更新。

> 有 NAS？把数据目录映射到 `/mnt/data_md0/Stock_Backtesting` 即可通过 SMB 共享给 PC。

### 2. 安装回测依赖

```bash
pip install -r requirements.txt
```

### 3. 配置数据路径

编辑 `backtest/data/reader.py`，将 `nas_path` 改为你的数据目录：

```python
nas_path = Path(r'\\你的NAS\共享\Stock_Backtesting')
```

或者设置环境变量：

```bash
export STOCK_DATA_DIR=/path/to/your/data
```

### 4. 跑一次验证

```bash
python backtest/validate.py
```

对巨化股份(600160)跑默认参数 + 参数网格扫描，验证系统是否正常。

---

## 🧪 信号系统

### A类 · 量价信号
| 信号 | 方向 | 逻辑 |
|------|:--:|------|
| `volume_shrink_bottom` | 买 | 缩量下跌企稳 |
| `volume_dry_breakout` | 买 | 地量横盘突破 |
| `volume_surge_top` | 卖 | 放量大涨见顶 |
| `heavy_volume_stall` | 卖 | 天量滞涨 |

### B类 · 趋势信号
| 信号 | 方向 | 逻辑 |
|------|:--:|------|
| `ma_golden_cross` | 买 | 均线金叉 |
| `macd_golden_cross` | 买 | MACD金叉 |
| `ma_death_cross` | 卖 | 均线死叉 |
| `macd_death_cross` | 卖 | MACD死叉 |

### C类 · 极端值信号
| 信号 | 方向 | 逻辑 |
|------|:--:|------|
| `rsi_oversold` | 买 | RSI < 30 |
| `bollinger_lower` | 买 | 触及布林下轨 |
| `kdj_oversold` | 买 | KDJ J < 0 |
| `rsi_overbought` | 卖 | RSI > 70 |
| `bollinger_upper` | 卖 | 突破布林上轨 |
| `kdj_overbought` | 卖 | KDJ J > 100 |

---

## 📊 回测示例

### CLI 模式

```bash
# 参数网格扫描 (一次性试完所有参数组合)
python backtest/run.py --code 600160 \
  --buy volume_shrink_bottom --sell volume_surge_top \
  --grid --start 2021-01-01 --plot

# 输出:
# [Top] 参数排行榜 (共32组)
#  #1  0.5  3.0  10  +445.66%  86  60%
#  #2  0.6  3.0  10  +429.24%  121  56%
#  #3  0.5  2.5  10  +425.10%  91  59%
```

### Python API

```python
from backtest.data.reader import DataReader
from backtest.engine.runner import BacktestRunner

reader = DataReader()
runner = BacktestRunner()

# 单次回测
result = runner.run_single(
    code='600160',
    buy_signal='volume_shrink_bottom',
    sell_signal='volume_surge_top',
    buy_params={'shrink_ratio': 0.5, 'vol_window': 20},
    sell_params={'surge_ratio': 2.0, 'vol_window': 20},
    start='2021-01-01',
)
print(f"收益: {result['total_return_pct']:+.2f}%")
```

### 自然语言模式 (Claude Code)

```
你: "帮我对万华化学试试缩量买入，最近5年，跟化工ETF比"
AI: [调用 run.py → 本地回测 → 展示结果]
```

详见 [`docs/CLAUDE.md`](docs/CLAUDE.md)

---

## 🔒 隐私

- **所有数据在本地存储和处理**
- **不上传任何数据到外部 API**
- **不需要任何付费服务**
- 数据源: [BaoStock](http://baostock.com) (免费, 无需注册)

---

## 🛠️ 技术栈

| 层 | 选型 |
|------|------|
| 回测引擎 | [backtrader](https://github.com/mementum/backtrader) |
| 数据源 | BaoStock (A股日线) |
| 存储格式 | Apache Parquet |
| 数据管道 | Docker + APScheduler |
| AI 交互 | Claude Code CLI |
| 图表 | matplotlib + seaborn |

---

## 📄 License

MIT © 2026

---

## ⚠️ 免责声明

本项目仅供学习和研究使用。回测结果不代表未来收益。投资有风险，入市需谨慎。
