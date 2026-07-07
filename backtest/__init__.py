"""
AStockLab — A股全市场离线回测平台

用法:
    from backtest.data.reader import DataReader
    from backtest.engine.runner import BacktestRunner

    reader = DataReader()                    # 自动发现数据目录
    runner = BacktestRunner()                 # 创建回测运行器

    result = runner.run_single(               # 单次回测
        code='600160',
        buy_signal='volume_shrink_bottom',
        sell_signal='volume_surge_top',
        buy_params={'shrink_ratio': 0.5, 'vol_window': 20},
        sell_params={'surge_ratio': 2.0, 'vol_window': 20},
        start='2021-01-01',
    )
"""

__version__ = '1.0.0'
