"""
绩效指标计算与格式化输出
"""
import pandas as pd
import numpy as np
from typing import Dict, List


def calculate_all_metrics(trades_df: pd.DataFrame,
                           initial_cash: float = 100000,
                           benchmark_return: float = 0) -> Dict:
    """
    从交易明细计算完整绩效指标
    """
    metrics = {}

    # 交易次数
    metrics['total_trades'] = len(trades_df)
    if metrics['total_trades'] == 0:
        return {'total_trades': 0, 'error': '无交易记录'}

    # 盈利/亏损
    profits = trades_df[trades_df['profit'] > 0]
    losses = trades_df[trades_df['profit'] < 0]

    metrics['won_trades'] = len(profits)
    metrics['lost_trades'] = len(losses)
    metrics['win_rate'] = len(profits) / len(trades_df) * 100

    # 盈亏比
    avg_win = profits['profit_pct'].mean() if len(profits) > 0 else 0
    avg_loss = abs(losses['profit_pct'].mean()) if len(losses) > 0 else 0
    metrics['avg_win_pct'] = avg_win
    metrics['avg_loss_pct'] = -avg_loss
    metrics['profit_loss_ratio'] = avg_win / avg_loss if avg_loss > 0 else np.inf

    # 收益
    metrics['total_return_pct'] = trades_df['profit_pct'].sum()
    metrics['avg_return_per_trade'] = trades_df['profit_pct'].mean()
    metrics['max_single_win'] = trades_df['profit_pct'].max()
    metrics['max_single_loss'] = trades_df['profit_pct'].min()

    # 持仓天数
    metrics['avg_hold_days'] = trades_df['hold_days'].mean()
    metrics['max_hold_days'] = trades_df['hold_days'].max()
    metrics['min_hold_days'] = trades_df['hold_days'].min()

    # 相对基准
    metrics['benchmark_return_pct'] = benchmark_return
    metrics['excess_return_pct'] = metrics['total_return_pct'] - benchmark_return

    # 年化收益
    total_days = trades_df['hold_days'].sum()
    if total_days > 0:
        metrics['annualized_return'] = (1 + metrics['total_return_pct']/100) ** (365/total_days) - 1
        metrics['annualized_return_pct'] = metrics['annualized_return'] * 100
    else:
        metrics['annualized_return_pct'] = 0

    # 连续亏损
    metrics['max_consecutive_losses'] = _max_consecutive(trades_df['profit'] < 0)

    return metrics


def _max_consecutive(series: pd.Series) -> int:
    """计算最大连续 True 次数"""
    max_count = 0
    current = 0
    for v in series:
        if v:
            current += 1
            max_count = max(max_count, current)
        else:
            current = 0
    return max_count


def format_results_table(results: pd.DataFrame) -> str:
    """格式化结果为终端友好的表格"""
    if results.empty:
        return "无有效结果"

    cols = [
        ('code', '代码', '{:>8s}'),
        ('total_return_pct', '收益率%', '{:>+8.2f}'),
        ('benchmark_return_pct', '基准%', '{:>+8.2f}'),
        ('excess_return_pct', '超额%', '{:>+8.2f}'),
        ('sharpe_ratio', '夏普', '{:>7.2f}'),
        ('max_drawdown_pct', '最大回撤%', '{:>10.2f}'),
        ('win_rate', '胜率%', '{:>7.1f}'),
        ('total_trades', '交易次数', '{:>8d}'),
        ('buy_signal', '买入信号', '{:>20s}'),
        ('sell_signal', '卖出信号', '{:>20s}'),
    ]

    lines = []
    header = ' | '.join(f'{h:^{len(f.format(0))}}' for _, h, f in cols)
    lines.append(header)
    lines.append('-' * len(header))

    for _, row in results.iterrows():
        parts = []
        for col_name, _, fmt in cols:
            val = row.get(col_name, '')
            if isinstance(val, float):
                parts.append(fmt.format(val))
            elif isinstance(val, int):
                parts.append(fmt.format(val))
            else:
                parts.append(f'{str(val):>20s}')
        lines.append(' | '.join(parts))

    return '\n'.join(lines)


def format_top_rankings(results: pd.DataFrame, top_n: int = 10) -> str:
    """格式化参数排行榜"""
    if results.empty:
        return "无有效结果"

    # 按夏普比率排序
    ranked = results.sort_values('sharpe_ratio', ascending=False).head(top_n)

    lines = [f"\n{'='*80}"]
    lines.append(f"  🏆 参数网格回测 — TOP {top_n} 排行榜 (按夏普比率)")
    lines.append(f"{'='*80}\n")

    for i, (_, row) in enumerate(ranked.iterrows(), 1):
        medal = '🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'{i}.'
        lines.append(f"  {medal} 收益:{row.get('total_return_pct',0):+.2f}%  "
                     f"夏普:{row.get('sharpe_ratio',0):.2f}  "
                     f"胜率:{row.get('win_rate',0):.0f}%  "
                     f"回撤:{row.get('max_drawdown_pct',0):.2f}%")
        lines.append(f"     买入参数: {row.get('buy_params','')}")
        lines.append(f"     卖出参数: {row.get('sell_params','')}")
        lines.append("")

    # 统计概要
    avg_ret = ranked['total_return_pct'].mean()
    avg_sharpe = ranked['sharpe_ratio'].mean()
    lines.append(f"  📊 TOP{top_n} 平均收益: {avg_ret:+.2f}%  平均夏普: {avg_sharpe:.2f}")

    return '\n'.join(lines)
