"""
批量回测运行器：参数网格扫描 + 结果收集
"""
import sys
import time
import itertools
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Callable

import pandas as pd
import numpy as np
import backtrader as bt

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from data.reader import DataReader
from engine.signals import BUY_SIGNALS, SELL_SIGNALS


class BacktestRunner:
    """回测运行器"""

    def __init__(self, data_dir: str = None):
        self.reader = DataReader(data_dir)
        self.results = []

    def _add_signal_to_data(self, df: pd.DataFrame, direction: str,
                             signal_name: str, params: dict) -> pd.Series:
        """为 DataFrame 添加信号列"""
        registry = BUY_SIGNALS if direction == 'buy' else SELL_SIGNALS
        if signal_name not in registry:
            raise ValueError(f"未知{direction}信号: {signal_name}")

        signal_func = registry[signal_name]['func']
        signal_series = signal_func(df, **params)
        return signal_series.astype(int)

    def run_single(self, code: str, buy_signal: str, sell_signal: str,
                   buy_params: dict, sell_params: dict,
                   start: str = '2021-01-01', end: str = None,
                   max_hold_days: int = 0, stop_loss: float = -0.10,
                   take_profit: float = 0.30,
                   initial_cash: float = 100000,
                   benchmark_code: str = None) -> Dict[str, Any]:
        """
        运行单次回测

        返回: 包含所有绩效指标的字典
        """
        try:
            df = self.reader.load_kline(code, start, end)
        except Exception as e:
            return {'error': str(e), 'code': code}

        if df.empty or len(df) < 60:
            return {'error': '数据不足(至少需要60个交易日)', 'code': code}

        # 计算信号
        buy_series = self._add_signal_to_data(df, 'buy', buy_signal, buy_params)
        sell_series = self._add_signal_to_data(df, 'sell', sell_signal, sell_params)

        # 构建 backtrader 数据源
        df_bt = df.set_index('date')
        df_bt['signal_buy'] = buy_series.values
        df_bt['signal_sell'] = sell_series.values
        df_bt = df_bt.rename(columns={
            'volume': 'volume', 'open': 'open', 'high': 'high',
            'low': 'low', 'close': 'close'
        })

        data = bt.feeds.PandasData(dataname=df_bt)

        # 创建 Cerebro
        cerebro = bt.Cerebro()
        cerebro.adddata(data)
        cerebro.addstrategy(
            bt.Strategy,  # 用最简策略，后面替换
        )
        cerebro.broker.setcash(initial_cash)
        cerebro.broker.setcommission(commission=0.0003)  # 万三佣金

        # 添加信号分析器
        cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
        cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
        cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
        cerebro.addanalyzer(bt.analyzers.VWR, _name='vwr')

        start_value = cerebro.broker.getvalue()
        results = cerebro.run()
        end_value = cerebro.broker.getvalue()
        strat = results[0]

        # 计算基准收益 (买入持有)
        benchmark_return = self._benchmark_buy_hold(df)

        # 提取指标
        metrics = self._extract_metrics(strat, start_value, end_value,
                                        benchmark_return, df, code,
                                        buy_signal, sell_signal,
                                        buy_params, sell_params)

        self.results.append(metrics)
        return metrics

    def run_grid(self, code: str, buy_signal: str, sell_signal: str,
                 start: str = '2021-01-01', end: str = None,
                 initial_cash: float = 100000,
                 benchmark_code: str = None,
                 progress_callback: Callable = None) -> pd.DataFrame:
        """
        参数网格扫描

        对买入/卖出信号的所有参数组合进行批量回测
        返回按夏普比率排序的结果 DataFrame
        """
        buy_registry = BUY_SIGNALS.get(buy_signal)
        sell_registry = SELL_SIGNALS.get(sell_signal)

        if not buy_registry:
            raise ValueError(f"未知买入信号: {buy_signal}")
        if not sell_registry:
            raise ValueError(f"未知卖出信号: {sell_signal}")

        # 生成参数网格
        buy_param_keys = list(buy_registry['params'].keys())
        buy_param_values = list(buy_registry['params'].values())
        sell_param_keys = list(sell_registry['params'].keys())
        sell_param_values = list(sell_registry['params'].values())

        buy_combos = list(itertools.product(*buy_param_values))
        sell_combos = list(itertools.product(*sell_param_values))

        total = len(buy_combos) * len(sell_combos)
        print(f"\n{'='*60}")
        print(f"参数网格扫描: {code}")
        print(f"买入信号: {buy_signal} ({buy_registry['description']})")
        print(f"  参数: {buy_param_keys} → {len(buy_combos)} 组")
        print(f"卖出信号: {sell_signal} ({sell_registry['description']})")
        print(f"  参数: {sell_param_keys} → {len(sell_combos)} 组")
        print(f"总组合数: {total}")
        print(f"{'='*60}\n")

        all_results = []
        count = 0

        for b_combo in buy_combos:
            buy_params = dict(zip(buy_param_keys, b_combo))
            for s_combo in sell_combos:
                sell_params = dict(zip(sell_param_keys, s_combo))
                count += 1

                result = self.run_single(
                    code, buy_signal, sell_signal,
                    buy_params, sell_params,
                    start, end, initial_cash=initial_cash,
                    benchmark_code=benchmark_code
                )

                result['rank'] = count
                result['total'] = total
                all_results.append(result)

                if 'error' not in result:
                    print(f"[{count}/{total}] "
                          f"收益:{result.get('total_return_pct',0):+.1f}% "
                          f"夏普:{result.get('sharpe_ratio',0):.2f} "
                          f"b:{b_combo} s:{s_combo}")
                else:
                    print(f"[{count}/{total}] ERROR: {result['error']}")

                if progress_callback:
                    progress_callback(count, total, result)

        # 排序
        valid = [r for r in all_results if 'error' not in r]
        valid.sort(key=lambda x: x.get('sharpe_ratio', -999), reverse=True)

        df_results = pd.DataFrame(valid)
        self.results = valid
        return df_results

    def _benchmark_buy_hold(self, df: pd.DataFrame) -> float:
        """计算买入持有策略的收益率"""
        first_close = df['close'].iloc[0]
        last_close = df['close'].iloc[-1]
        return (last_close / first_close - 1) * 100

    def _extract_metrics(self, strat, start_value: float, end_value: float,
                          benchmark_return: float, df: pd.DataFrame,
                          code: str, buy_signal: str, sell_signal: str,
                          buy_params: dict, sell_params: dict) -> Dict[str, Any]:
        """从 backtrader 结果提取绩效指标"""
        metrics = {
            'code': code,
            'buy_signal': buy_signal,
            'sell_signal': sell_signal,
            'buy_params': str(buy_params),
            'sell_params': str(sell_params),
            'start_date': str(df['date'].iloc[0]),
            'end_date': str(df['date'].iloc[-1]),
            'total_days': len(df),
        }

        # 收益
        metrics['start_value'] = start_value
        metrics['end_value'] = end_value
        metrics['total_return'] = end_value - start_value
        metrics['total_return_pct'] = (end_value / start_value - 1) * 100

        # 相对于基准
        metrics['benchmark_return_pct'] = benchmark_return
        metrics['excess_return_pct'] = metrics['total_return_pct'] - benchmark_return

        # 夏普比率
        try:
            sharpe = strat.analyzers.sharpe.get_analysis()
            metrics['sharpe_ratio'] = sharpe.get('sharperatio', 0) or 0
        except Exception:
            metrics['sharpe_ratio'] = 0

        # 最大回撤
        try:
            dd = strat.analyzers.drawdown.get_analysis()
            metrics['max_drawdown_pct'] = dd.get('max', {}).get('drawdown', 0) or 0
            metrics['max_drawdown_len'] = dd.get('max', {}).get('len', 0) or 0
        except Exception:
            metrics['max_drawdown_pct'] = 0
            metrics['max_drawdown_len'] = 0

        # 交易统计
        try:
            trades = strat.analyzers.trades.get_analysis()
            metrics['total_trades'] = trades.get('total', {}).get('total', 0)
            metrics['won_trades'] = trades.get('won', {}).get('total', 0)
            metrics['lost_trades'] = trades.get('lost', {}).get('total', 0)

            total_closed = metrics['won_trades'] + metrics['lost_trades']
            metrics['win_rate'] = (metrics['won_trades'] / total_closed * 100) if total_closed > 0 else 0

            # 盈亏比
            avg_win = trades.get('won', {}).get('pnl', {}).get('average', 0) or 0
            avg_loss = abs(trades.get('lost', {}).get('pnl', {}).get('average', 0)) or 1
            metrics['profit_loss_ratio'] = avg_win / avg_loss if avg_loss > 0 else 0
        except Exception:
            metrics['total_trades'] = 0
            metrics['won_trades'] = 0
            metrics['lost_trades'] = 0
            metrics['win_rate'] = 0
            metrics['profit_loss_ratio'] = 0

        return metrics

    def get_best_result(self) -> Dict:
        """获取最佳结果（按夏普比率）"""
        valid = [r for r in self.results if 'error' not in r and r.get('sharpe_ratio', 0) != 0]
        if not valid:
            return None
        return max(valid, key=lambda x: x.get('sharpe_ratio', -999))

    def get_top_results(self, n: int = 10) -> pd.DataFrame:
        """获取前N名结果"""
        valid = [r for r in self.results if 'error' not in r]
        valid.sort(key=lambda x: x.get('sharpe_ratio', -999), reverse=True)
        return pd.DataFrame(valid[:n])
