#!/usr/bin/env python3
"""
回测平台 CLI 入口

用法示例:
    # 单只股票，单组参数
    python run.py --code 600160 --buy volume_shrink_bottom --sell volume_surge_top \
                  --buy-params '{"shrink_ratio":0.5,"vol_window":20}' \
                  --sell-params '{"surge_ratio":2.0,"vol_window":20}' \
                  --start 2021-01-01 --plot

    # 参数网格扫描
    python run.py --code 600160 --buy volume_shrink_bottom --sell volume_surge_top \
                  --grid --start 2021-01-01 --plot

    # 批量多只股票
    python run.py --codes 600160,600309,601390 --buy volume_shrink_bottom \
                  --sell volume_surge_top --grid --start 2021-01-01
"""
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from data.reader import DataReader
from engine.signals import BUY_SIGNALS, SELL_SIGNALS
from engine.runner import BacktestRunner
from report.metrics import format_top_rankings, format_results_table
from report.charts import plot_equity_curve
from report.heatmap import plot_param_heatmap, plot_metric_distribution


def parse_params(params_str: str) -> dict:
    """解析 JSON 参数字符串"""
    if not params_str:
        return {}
    try:
        return json.loads(params_str)
    except json.JSONDecodeError:
        # 尝试 key=value,key=value 格式
        result = {}
        for pair in params_str.split(','):
            if '=' in pair:
                k, v = pair.split('=', 1)
                try:
                    result[k.strip()] = float(v.strip())
                except ValueError:
                    result[k.strip()] = v.strip()
        return result


def cmd_list_signals():
    """列出所有可用信号"""
    print("\n📈 可用买入信号:")
    print("-" * 50)
    for name, info in BUY_SIGNALS.items():
        print(f"  {name:25s} [{info['category']}类] {info['description']}")
        params_str = ', '.join(f'{k}={v}' for k, v in info['params'].items())
        print(f"  {'':25s}  参数: {params_str}")

    print("\n📉 可用卖出信号:")
    print("-" * 50)
    for name, info in SELL_SIGNALS.items():
        print(f"  {name:25s} [{info['category']}类] {info['description']}")
        params_str = ', '.join(f'{k}={v}' for k, v in info['params'].items())
        print(f"  {'':25s}  参数: {params_str}")


def cmd_run(args):
    """执行回测"""
    runner = BacktestRunner(data_dir=args.data_dir)

    codes = [c.strip() for c in args.codes.split(',')] if args.codes else [args.code]

    all_results = []

    for code in codes:
        print(f"\n{'='*60}")
        print(f"回测标的: {code}")
        print(f"{'='*60}")

        if args.grid:
            # 参数网格扫描
            results = runner.run_grid(
                code=code,
                buy_signal=args.buy,
                sell_signal=args.sell,
                start=args.start,
                end=args.end,
                benchmark_code=args.benchmark,
            )

            if not results.empty:
                all_results.append(results)

                # 输出排行榜
                print(format_top_rankings(results, top_n=args.top_n))

                # 生成图表
                if args.plot:
                    try:
                        # 热力图
                        heatmap_path = plot_param_heatmap(
                            results, metric='total_return_pct',
                            title=f'{code} 参数热力图: 收益率%',
                            save_path=f'{code}_heatmap.png'
                        )
                        print(f"\n📊 热力图已保存: {heatmap_path}")

                        # 收益分布
                        dist_path = plot_metric_distribution(
                            results, metric='total_return_pct',
                            title=f'{code} 收益分布 (n={len(results)})',
                            save_path=f'{code}_distribution.png'
                        )
                        print(f"📊 收益分布图已保存: {dist_path}")
                    except Exception as e:
                        print(f"⚠️ 图表生成失败: {e}")
        else:
            # 单次回测
            buy_params = parse_params(args.buy_params)
            sell_params = parse_params(args.sell_params)

            result = runner.run_single(
                code=code,
                buy_signal=args.buy,
                sell_signal=args.sell,
                buy_params=buy_params,
                sell_params=sell_params,
                start=args.start,
                end=args.end,
                benchmark_code=args.benchmark,
            )

            if 'error' in result:
                print(f"❌ 回测失败: {result['error']}")
            else:
                all_results.append(pd.DataFrame([result]))
                print(format_results_table(pd.DataFrame([result])))

    # 多只股票汇总
    if len(codes) > 1 and all_results:
        combined = pd.concat(all_results, ignore_index=True)
        print(f"\n{'='*60}")
        print(f"📊 多标的汇总排名")
        print(f"{'='*60}")
        combined = combined.sort_values('excess_return_pct', ascending=False)
        print(format_results_table(combined))


def cmd_search(args):
    """搜索标的"""
    reader = DataReader(data_dir=args.data_dir)
    results = reader.search_stock(args.keyword)
    if results.empty:
        print(f"未找到匹配 '{args.keyword}' 的标的")
    else:
        print(f"\n找到 {len(results)} 个匹配:")
        for _, row in results.head(20).iterrows():
            code = row.get('raw_code', row.get('code', ''))
            name = row.get('name', '')
            print(f"  {code:10s} {name}")


def main():
    parser = argparse.ArgumentParser(
        description='A股回测平台',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py --list                          # 列出所有可用信号
  python run.py --search 巨化                    # 搜索标的
  python run.py --code 600160 --buy volume_shrink_bottom --sell volume_surge_top --grid --start 2021-01-01
  python run.py --codes 600160,600309 --buy volume_shrink_bottom --sell volume_surge_top --grid
        """
    )

    # 操作模式
    parser.add_argument('--list', action='store_true', help='列出所有可用信号')
    parser.add_argument('--search', metavar='KEYWORD', help='搜索标的 (代码或名称)')

    # 标的
    parser.add_argument('--code', help='股票代码 (单只)')
    parser.add_argument('--codes', help='股票代码列表 (逗号分隔)')
    parser.add_argument('--benchmark', help='基准代码 (如 000001 上证指数)')

    # 信号
    parser.add_argument('--buy', help='买入信号名称')
    parser.add_argument('--sell', help='卖出信号名称')
    parser.add_argument('--buy-params', help='买入参数 (JSON或key=val格式)')
    parser.add_argument('--sell-params', help='卖出参数 (JSON或key=val格式)')

    # 模式
    parser.add_argument('--grid', action='store_true', help='启用参数网格扫描')

    # 时间范围
    parser.add_argument('--start', default='2021-01-01', help='起始日期 (默认2021-01-01)')
    parser.add_argument('--end', help='结束日期 (默认今天)')

    # 输出选项
    parser.add_argument('--plot', action='store_true', help='生成图表')
    parser.add_argument('--top-n', type=int, default=10, help='排行榜显示前N名 (默认10)')
    parser.add_argument('--data-dir', help='数据目录路径')
    parser.add_argument('--output', help='结果保存路径 (JSON)')

    args = parser.parse_args()

    if args.list:
        cmd_list_signals()
    elif args.search:
        cmd_search(args)
    elif args.code or args.codes:
        if not args.buy or not args.sell:
            print("❌ 请指定 --buy 和 --sell 信号名称\n")
            print("可用信号列表:")
            cmd_list_signals()
            sys.exit(1)
        cmd_run(args)
    else:
        parser.print_help()
        print("\n提示: 使用 --list 查看所有可用信号")


if __name__ == '__main__':
    import pandas as pd
    main()
