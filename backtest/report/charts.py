"""
图表生成：收益曲线、买卖点标注、与基准对比
"""
import os
import matplotlib
matplotlib.use('Agg')  # 非交互式后端
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

# 中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


def plot_equity_curve(df: pd.DataFrame,
                       buy_signals: pd.Series = None,
                       sell_signals: pd.Series = None,
                       benchmark_df: pd.DataFrame = None,
                       title: str = None,
                       save_path: str = None) -> str:
    """
    绘制收益曲线图

    df: 股价数据 (需要 date, close 列)
    buy_signals: 买入信号日期序列
    sell_signals: 卖出信号日期序列
    benchmark_df: 基准数据 (如指数或板块ETF)
    """
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8),
                                    gridspec_kw={'height_ratios': [3, 1]},
                                    sharex=True)

    # 上图：价格走势 + 买卖点
    dates = pd.to_datetime(df['date'])
    close = df['close']

    ax1.plot(dates, close, color='#333333', linewidth=1, alpha=0.7, label='收盘价')

    # 买卖点标注
    if buy_signals is not None and buy_signals.sum() > 0:
        buy_dates = dates[buy_signals.astype(bool)]
        buy_prices = close[buy_signals.astype(bool)]
        ax1.scatter(buy_dates, buy_prices, color='red', marker='^',
                    s=80, zorder=5, label=f'买入 ({buy_signals.sum()}次)', alpha=0.8)

    if sell_signals is not None and sell_signals.sum() > 0:
        sell_dates = dates[sell_signals.astype(bool)]
        sell_prices = close[sell_signals.astype(bool)]
        ax1.scatter(sell_dates, sell_prices, color='green', marker='v',
                    s=80, zorder=5, label=f'卖出 ({sell_signals.sum()}次)', alpha=0.8)

    # 均线
    ma20 = close.rolling(window=20).mean()
    ma60 = close.rolling(window=60).mean()
    ax1.plot(dates, ma20, color='#e74c3c', linewidth=0.8, alpha=0.6, label='MA20')
    ax1.plot(dates, ma60, color='#3498db', linewidth=0.8, alpha=0.6, label='MA60')

    ax1.set_ylabel('价格 (元)')
    ax1.legend(loc='upper left', fontsize=8)
    ax1.grid(True, alpha=0.3)
    if title:
        ax1.set_title(title, fontsize=14, fontweight='bold')

    # 下图：成交量
    if 'volume' in df.columns:
        colors = ['red' if df['close'].iloc[i] >= df['close'].iloc[i-1]
                  else 'green' for i in range(1, len(df))]
        colors = ['gray'] + colors
        ax2.bar(dates, df['volume'] / 10000, color=colors, alpha=0.6, width=1)
        ax2.set_ylabel('成交量 (万手)')
        ax2.grid(True, alpha=0.3)

    ax2.set_xlabel('日期')
    fig.autofmt_xdate()

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()
        return save_path
    else:
        # 保存到临时文件
        tmp_path = Path(__file__).parent.parent.parent / 'charts_temp.png'
        plt.savefig(str(tmp_path), dpi=150, bbox_inches='tight')
        plt.close()
        return str(tmp_path)


def plot_benchmark_comparison(strategy_returns: pd.Series,
                                benchmark_returns: pd.Series = None,
                                benchmark_label: str = '买入持有',
                                title: str = None,
                                save_path: str = None) -> str:
    """
    策略 vs 基准 累计收益对比图
    """
    fig, ax = plt.subplots(figsize=(14, 6))

    # 累计收益曲线
    strategy_cum = (1 + strategy_returns).cumprod()
    ax.plot(strategy_cum.index, strategy_cum.values,
            color='#e74c3c', linewidth=2, label=f'策略收益')

    if benchmark_returns is not None:
        bench_cum = (1 + benchmark_returns).cumprod()
        ax.plot(bench_cum.index, bench_cum.values,
                color='#3498db', linewidth=2, linestyle='--',
                label=f'{benchmark_label}')

    # 基准线
    ax.axhline(y=1, color='gray', linewidth=0.5, linestyle=':')

    ax.set_ylabel('累计收益 (倍数)')
    ax.legend(loc='upper left')
    ax.grid(True, alpha=0.3)
    if title:
        ax.set_title(title, fontsize=14, fontweight='bold')

    fig.autofmt_xdate()
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()
        return save_path
    else:
        tmp_path = Path(__file__).parent.parent.parent / 'benchmark_temp.png'
        plt.savefig(str(tmp_path), dpi=150, bbox_inches='tight')
        plt.close()
        return str(tmp_path)
