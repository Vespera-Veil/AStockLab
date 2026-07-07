#!/usr/bin/env python3
"""
系统可行性验证：巨化股份(600160) 缩量买入+放量卖出 首次回测
不使用 backtrader，直接用信号函数 + 模拟交易，快速出结果
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd
import numpy as np
from datetime import datetime

from data.reader import DataReader
from engine.signals import (
    signal_volume_shrink_bottom,
    signal_volume_surge_top,
    signal_volume_dry_breakout,
    signal_ma_golden_cross,
    signal_rsi_oversold,
    signal_bollinger_lower,
)


def backtest_simple(df, buy_signal_fn, sell_signal_fn, buy_params, sell_params,
                     initial_cash=100000, max_hold_days=60):
    """
    简单回测引擎：逐日检查信号，模拟交易
    """
    # 计算信号
    buy_signals = buy_signal_fn(df, **buy_params)
    sell_signals = sell_signal_fn(df, **sell_params)

    trades = []
    in_position = False
    buy_date = None
    buy_price = 0
    shares = 0
    cash = initial_cash

    for i in range(len(df)):
        date = df['date'].iloc[i]
        close = df['close'].iloc[i]

        if in_position:
            hold_days = (date - buy_date).days
            should_sell = False
            reason = ""

            # 卖出条件
            if sell_signals.iloc[i]:
                should_sell = True
                reason = "信号卖出"
            elif max_hold_days > 0 and hold_days >= max_hold_days:
                should_sell = True
                reason = f"持仓超{max_hold_days}天"

            if should_sell:
                sell_amount = shares * close
                profit = sell_amount - (shares * buy_price)
                profit_pct = (close / buy_price - 1) * 100

                trades.append({
                    'buy_date': str(buy_date)[:10],
                    'sell_date': str(date)[:10],
                    'buy_price': round(buy_price, 2),
                    'sell_price': round(close, 2),
                    'shares': shares,
                    'profit': round(profit, 0),
                    'profit_pct': round(profit_pct, 2),
                    'hold_days': hold_days,
                    'reason': reason,
                })

                cash += sell_amount
                in_position = False
                buy_date = None
                shares = 0

        else:
            # 买入条件
            if buy_signals.iloc[i] and i > 60:  # 前60天不够计算均线
                shares = int(cash / close / 100) * 100  # 按手取整
                if shares > 0:
                    cash -= shares * close
                    in_position = True
                    buy_date = date
                    buy_price = close

    # 如果还持有，按最后一天收盘价强制平仓
    if in_position:
        last_close = df['close'].iloc[-1]
        profit = shares * last_close - shares * buy_price
        profit_pct = (last_close / buy_price - 1) * 100
        trades.append({
            'buy_date': str(buy_date)[:10],
            'sell_date': str(df['date'].iloc[-1])[:10],
            'buy_price': round(buy_price, 2),
            'sell_price': round(last_close, 2),
            'shares': shares,
            'profit': round(profit, 0),
            'profit_pct': round(profit_pct, 2),
            'hold_days': (df['date'].iloc[-1] - buy_date).days,
            'reason': '期末平仓',
        })

    return trades, buy_signals, sell_signals


def print_report(trades, df, buy_params, sell_params):
    """打印回测报告"""
    if not trades:
        print("\n[!] 无交易信号触发")
        return

    # 交易明细
    print(f"\n{'='*80}")
    print(f"  [=] 巨化股份 (600160) 回测报告")
    print(f"  [Date] 数据区间: {str(df['date'].iloc[0])[:10]} ~ {str(df['date'].iloc[-1])[:10]}")
    print(f"  [Strategy] 策略: 缩量下跌企稳→买入 | 放量大涨见顶→卖出")
    print(f"  [Params] 买入参数: {buy_params}")
    print(f"  [Params] 卖出参数: {sell_params}")
    print(f"{'='*80}")

    print(f"\n{'─'*70}")
    print(f"  [List] 逐笔交易明细")
    print(f"{'─'*70}")
    print(f"  {'买入日':>10s}  {'卖出日':>10s}  {'买入价':>8s}  {'卖出价':>8s}  {'收益率':>8s}  {'持仓':>5s}  {'原因'}")
    print(f"  {'─'*70}")

    for t in trades:
        color = '[+]' if t['profit_pct'] > 0 else '[-]'
        print(f"  {color} {t['buy_date']}  {t['sell_date']}  "
              f"¥{t['buy_price']:>7.2f}  ¥{t['sell_price']:>7.2f}  "
              f"{t['profit_pct']:>+7.2f}%  {t['hold_days']:>4d}天  {t['reason']}")

    # 绩效统计
    profits = [t['profit_pct'] for t in trades]
    wins = [p for p in profits if p > 0]
    losses = [p for p in profits if p <= 0]
    total_return = sum(profits)
    win_rate = len(wins) / len(profits) * 100 if profits else 0
    avg_win = np.mean(wins) if wins else 0
    avg_loss = np.mean(losses) if losses else 0

    # 买入持有基准
    buy_hold = (df['close'].iloc[-1] / df['close'].iloc[0] - 1) * 100

    print(f"\n{'─'*70}")
    print(f"  [Stats] 绩效指标")
    print(f"{'─'*70}")
    print(f"  交易次数:      {len(trades):>8d} 次")
    print(f"  盈利次数:      {len(wins):>8d} 次  ({win_rate:.0f}%)")
    print(f"  总收益率:      {total_return:>+8.2f} %")
    print(f"  平均盈利:      {avg_win:>+8.2f} %")
    print(f"  平均亏损:      {avg_loss:>+8.2f} %")
    print(f"  盈亏比:        {abs(avg_win/avg_loss) if avg_loss else 99:>8.2f}")
    print(f"  平均持仓:      {np.mean([t['hold_days'] for t in trades]):>8.0f} 天")
    print(f"")
    print(f"  策略收益:      {total_return:>+8.2f} %")
    print(f"  买入持有:      {buy_hold:>+8.2f} %")
    print(f"  {'[OK] 超额收益:' if total_return > buy_hold else '[!] 跑输基准:'}  {total_return - buy_hold:>+8.2f} %")
    print(f"{'─'*70}")


def run_grid_scan(df):
    """参数网格扫描：多组参数批量回测"""
    print("\n[Scan] 参数网格扫描中...\n")

    shrink_ratios = [0.3, 0.4, 0.5, 0.6]
    surge_ratios = [1.5, 2.0, 2.5, 3.0]
    vol_windows = [10, 20]

    results = []
    total = len(shrink_ratios) * len(surge_ratios) * len(vol_windows)

    for shrink in shrink_ratios:
        for surge in surge_ratios:
            for vw in vol_windows:
                buy_params = {'shrink_ratio': shrink, 'vol_window': vw,
                               'price_window': 5, 'price_stop_pct': 0.02}
                sell_params = {'surge_ratio': surge, 'vol_window': vw,
                                'price_rise_pct': 0.03}

                trades, _, _ = backtest_simple(
                    df, signal_volume_shrink_bottom, signal_volume_surge_top,
                    buy_params, sell_params
                )

                if trades:
                    profits = [t['profit_pct'] for t in trades]
                    total_ret = sum(profits)
                    wins = [p for p in profits if p > 0]
                    win_rate = len(wins) / len(profits) * 100
                else:
                    total_ret = 0
                    win_rate = 0

                results.append({
                    'shrink_ratio': shrink,
                    'surge_ratio': surge,
                    'vol_window': vw,
                    'total_return': total_ret,
                    'trades': len(trades),
                    'win_rate': win_rate,
                })

    # 排序
    results.sort(key=lambda x: x['total_return'], reverse=True)

    print(f"  [Top] 参数排行榜 (共{len(results)}组)")
    print(f"  {'─'*60}")
    print(f"  {'排名':>4s}  {'缩量':>6s}  {'放量':>6s}  {'窗口':>5s}  {'收益':>8s}  {'交易':>5s}  {'胜率':>6s}")
    print(f"  {'─'*60}")

    for i, r in enumerate(results[:10]):
        medal = ' #1' if i == 0 else ' #2' if i == 1 else ' #3' if i == 2 else f'{i+1:2d}.'
        print(f"  {medal:>4s}  {r['shrink_ratio']:>5.1f}  {r['surge_ratio']:>5.1f}  "
              f"{r['vol_window']:>4d}  {r['total_return']:>+7.2f}%  "
              f"{r['trades']:>4d}  {r['win_rate']:>5.0f}%")

    # 统计概要
    avg_ret = np.mean([r['total_return'] for r in results])
    pos_rate = sum(1 for r in results if r['total_return'] > 0) / len(results) * 100
    print(f"  {'─'*60}")
    print(f"  平均收益: {avg_ret:+.2f}%  |  正收益比例: {pos_rate:.0f}%  |  最优: {results[0]['total_return']:+.2f}%")

    return results[0]  # 返回最优参数


if __name__ == '__main__':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    print("加载巨化股份数据...")
    reader = DataReader()
    df = reader.load_kline('600160')
    print(f"   数据量: {len(df)} 条日线 ({str(df['date'].iloc[0])[:10]} ~ {str(df['date'].iloc[-1])[:10]})")

    # 第一轮：默认参数单次回测
    trades, _, _ = backtest_simple(
        df,
        signal_volume_shrink_bottom,
        signal_volume_surge_top,
        {'shrink_ratio': 0.5, 'vol_window': 20, 'price_window': 5, 'price_stop_pct': 0.02},
        {'surge_ratio': 2.0, 'vol_window': 20, 'price_rise_pct': 0.03}
    )
    print_report(
        trades,
        df,
        {'shrink_ratio': 0.5, 'vol_window': 20},
        {'surge_ratio': 2.0, 'vol_window': 20}
    )

    # 第二轮：参数网格扫描
    best = run_grid_scan(df)

    print(f"\n[OK] 系统验证完成！最优参数: 缩量={best['shrink_ratio']}, 放量={best['surge_ratio']}, 窗口={best['vol_window']}")
