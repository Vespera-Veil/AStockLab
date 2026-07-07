"""
数据读取器：从本地 Parquet 文件读取K线数据，转换为 backtrader 格式

数据目录优先级:
  1. 环境变量 STOCK_DATA_DIR
  2. 构造函数参数 data_dir
  3. 常见 NAS 路径 (自动探测)
  4. 本地 ./data/store/
"""
import os
from pathlib import Path
from datetime import datetime
import pandas as pd
import backtrader as bt


class DataReader:
    """本地 Parquet 数据读取器"""

    def __init__(self, data_dir: str = None):
        if data_dir is None:
            data_dir = self._find_data_dir()

        self.data_dir = Path(data_dir)
        self.daily_dir = self.data_dir / 'daily'
        self.reference_dir = self.data_dir / 'reference'

    @staticmethod
    def _find_data_dir() -> str:
        """自动查找数据目录"""
        # 1. 环境变量优先
        env_dir = os.environ.get('STOCK_DATA_DIR')
        if env_dir and Path(env_dir).exists():
            return env_dir

        # 2. 常见 NAS 路径 (根据需要修改)
        common_paths = [
            r'\\YOUR_NAS\Stock_Backtesting',      # ← 修改为你的 NAS 路径
            '/mnt/data_md0/Stock_Backtesting',
            '/data',
        ]
        for p in common_paths:
            if Path(p).exists():
                return p

        # 3. 本地开发目录
        local_path = Path(__file__).parent.parent.parent / 'data' / 'store'
        local_path.mkdir(parents=True, exist_ok=True)
        return str(local_path)

        if not self.daily_dir.exists():
            raise FileNotFoundError(f"数据目录不存在: {self.daily_dir}")

    def get_stock_list(self) -> pd.DataFrame:
        """获取所有标的列表"""
        ref_file = self.reference_dir / 'stock_list.parquet'
        if ref_file.exists():
            return pd.read_parquet(ref_file)
        # Fallback: 扫描 daily 目录
        codes = [f.stem for f in self.daily_dir.glob('*.parquet')]
        return pd.DataFrame({'raw_code': codes, 'code': codes})

    def search_stock(self, keyword: str) -> pd.DataFrame:
        """按代码或名称搜索标的"""
        stocks = self.get_stock_list()
        mask = stocks['code'].str.contains(keyword, na=False)
        if 'name' in stocks.columns:
            mask |= stocks['name'].str.contains(keyword, na=False)
        return stocks[mask]

    def load_kline(self, code: str, start: str = None, end: str = None) -> pd.DataFrame:
        """
        加载单只股票的K线数据
        code: 纯数字代码，如 '600160'
        start/end: 'YYYY-MM-DD' 或 'YYYYMMDD'
        """
        filepath = self.daily_dir / f'{code}.parquet'
        if not filepath.exists():
            raise FileNotFoundError(f"数据文件不存在: {filepath}")

        df = pd.read_parquet(filepath)

        # 过滤日期范围
        if start:
            start_dt = pd.to_datetime(start)
            df = df[df['date'] >= start_dt]
        if end:
            end_dt = pd.to_datetime(end)
            df = df[df['date'] <= end_dt]

        if df.empty:
            raise ValueError(f"{code} 在指定日期范围内无数据")

        # 确保有日期索引，按日期排序
        df = df.sort_values('date').reset_index(drop=True)
        return df

    def to_backtrader_feed(self, code: str, start: str = None, end: str = None) -> bt.feeds.PandasData:
        """
        将本地数据转换为 backtrader 数据源
        """
        df = self.load_kline(code, start, end)

        # backtrader 要求日期作为索引
        df_bt = df.set_index('date')
        df_bt = df_bt.rename(columns={
            'volume': 'volume',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'close': 'close',
        })

        # 确保必要列存在
        required = ['open', 'high', 'low', 'close', 'volume']
        for col in required:
            if col not in df_bt.columns:
                raise ValueError(f"缺少必要列: {col}")

        return bt.feeds.PandasData(dataname=df_bt)

    def load_index(self, code: str = '000001', start: str = None, end: str = None) -> pd.DataFrame:
        """加载指数数据（默认上证指数）"""
        return self.load_kline(code, start, end)
