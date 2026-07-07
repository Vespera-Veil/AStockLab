"""
全量下载：A股所有标的历史日线数据 (1999-至今)
数据源: BaoStock (免费，无需API Key)
输出: Parquet 格式，按股票代码分文件存储
"""
import logging
import time
import io
import socket
import signal
import sys

import baostock as bs
import pandas as pd
from pathlib import Path

# 设置全局 socket 超时，防止网络请求无限挂起
socket.setdefaulttimeout(60)
from datetime import datetime


class TimeoutError(Exception):
    """自定义超时异常"""
    pass


def _timeout_handler(signum, frame):
    raise TimeoutError("下载超时")


# 单只股票下载超时（秒）
STOCK_TIMEOUT = 90

logger = logging.getLogger(__name__)

# 下载起止日期
START_DATE = '1999-01-01'
# K线字段列表
KLINE_FIELDS = 'date,open,high,low,close,preclose,volume,amount,turn,pctChg,isST'

# 批量保存时的批次大小
BATCH_SIZE = 100


def get_all_stocks():
    """获取所有A股标的列表 (含退市)"""
    logger.info("获取A股标的列表...")
    rs = bs.query_stock_basic()
    stocks = []
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        code = row[0]
        name = row[1]
        # 过滤：只保留沪深A股（代码以 sh. 或 sz. 开头）
        if code.startswith('sh.') or code.startswith('sz.'):
            stocks.append({
                'code': code,
                'name': name,
                'exchange': 'SH' if code.startswith('sh.') else 'SZ',
                'raw_code': code.split('.')[1]
            })
    logger.info(f"共获取 {len(stocks)} 只A股标的")
    return stocks


def download_one_stock(stock_code, stock_name, max_retries=2):
    """
    下载单只股票的全部历史日线数据
    带超时保护(signal alarm) + 重试机制
    返回 DataFrame，失败返回空 DataFrame
    """
    for attempt in range(max_retries + 1):
        try:
            # 设置超时信号（仅 Unix 有效）
            prev_handler = signal.signal(signal.SIGALRM, _timeout_handler)
            signal.alarm(STOCK_TIMEOUT)

            rs = bs.query_history_k_data_plus(
                stock_code,
                KLINE_FIELDS,
                start_date=START_DATE,
                end_date=datetime.now().strftime('%Y-%m-%d'),
                frequency='d',
                adjustflag='2'  # 前复权
            )

            if rs.error_code != '0':
                signal.alarm(0)  # 取消超时
                signal.signal(signal.SIGALRM, prev_handler)
                if attempt < max_retries:
                    time.sleep(2)
                    continue
                return pd.DataFrame()

            lines = []
            while rs.next():
                lines.append(rs.get_row_data())

            signal.alarm(0)  # 取消超时
            signal.signal(signal.SIGALRM, prev_handler)

            if not lines:
                return pd.DataFrame()

            df = pd.DataFrame(lines, columns=KLINE_FIELDS.split(','))

            # 类型转换
            numeric_cols = ['open', 'high', 'low', 'close', 'preclose',
                            'volume', 'amount', 'turn', 'pctChg']
            for col in numeric_cols:
                df[col] = pd.to_numeric(df[col], errors='coerce')

            df['date'] = pd.to_datetime(df['date'])
            df['code'] = stock_code.split('.')[1]  # 存纯数字代码
            df['name'] = stock_name
            df['isST'] = df['isST'].fillna('0')

            return df

        except TimeoutError:
            signal.alarm(0)
            if attempt < max_retries:
                logger.warning(f"下载 {stock_code} 超时，重试 {attempt+1}/{max_retries}")
                time.sleep(5)
            else:
                logger.warning(f"下载 {stock_code} 超时，已跳过")
                return pd.DataFrame()

        except Exception as e:
            signal.alarm(0)
            if attempt < max_retries:
                logger.debug(f"下载 {stock_code} 重试 {attempt+1}/{max_retries}: {e}")
                time.sleep(3)
            else:
                logger.debug(f"下载 {stock_code} 失败: {e}")
                return pd.DataFrame()

    return pd.DataFrame()


def save_stock_parquet(df, data_dir: Path):
    """保存单只股票的数据为 Parquet 文件，按代码分区"""
    if df.empty:
        return

    code = df['code'].iloc[0]
    filepath = data_dir / 'daily' / f'{code}.parquet'

    # 如果文件已存在，合并后去重
    if filepath.exists():
        existing = pd.read_parquet(filepath)
        df = pd.concat([existing, df], ignore_index=True)
        df = df.drop_duplicates(subset=['date'], keep='last')
        df = df.sort_values('date')

    df.to_parquet(filepath, index=False)


def download_full(data_dir: Path):
    """主函数：下载全市场数据"""
    # 登录 BaoStock
    lg = bs.login()
    logger.info(f"BaoStock 登录: {lg.error_msg}")

    if lg.error_code != '0':
        raise RuntimeError(f"BaoStock 登录失败: {lg.error_msg}")

    try:
        stocks = get_all_stocks()
        total = len(stocks)

        # 保存标的列表
        stocks_df = pd.DataFrame(stocks)
        stocks_df.to_parquet(data_dir / 'reference' / 'stock_list.parquet', index=False)
        stocks_df.to_csv(data_dir / 'reference' / 'stock_list.csv', index=False, encoding='utf-8-sig')
        logger.info(f"标的列表已保存: {total} 只")

        success_count = 0
        empty_count = 0
        start_time = time.time()

        for i, stock in enumerate(stocks):
            code = stock['code']
            name = stock['name']

            df = download_one_stock(code, name)

            if df.empty:
                empty_count += 1
            else:
                save_stock_parquet(df, data_dir)
                success_count += 1

            # 进度报告
            if (i + 1) % 100 == 0 or (i + 1) == total:
                elapsed = time.time() - start_time
                rate = (i + 1) / elapsed
                remaining = (total - i - 1) / rate / 60 if rate > 0 else 0
                logger.info(
                    f"进度: {i+1}/{total} ({100*(i+1)/total:.1f}%) | "
                    f"成功: {success_count} | 空: {empty_count} | "
                    f"速率: {rate:.1f} 只/秒 | 预计剩余: {remaining:.0f} 分钟"
                )

            # 速率控制
            time.sleep(0.05)

        elapsed = time.time() - start_time
        logger.info("=" * 60)
        logger.info(f"全量下载完成!")
        logger.info(f"  总标的: {total}")
        logger.info(f"  成功下载: {success_count}")
        logger.info(f"  无数据: {empty_count}")
        logger.info(f"  总耗时: {elapsed/60:.1f} 分钟")
        logger.info(f"  数据目录: {data_dir / 'daily'}")

    finally:
        bs.logout()
        logger.info("BaoStock 已登出")
