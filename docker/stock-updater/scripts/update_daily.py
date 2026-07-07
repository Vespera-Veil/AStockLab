"""
增量更新：下载当日K线数据，追加到已有 Parquet 文件
仅在交易日运行，周末/节假日自动跳过
"""
import logging
import time
from pathlib import Path

import baostock as bs
import pandas as pd

logger = logging.getLogger(__name__)

KLINE_FIELDS = 'date,open,high,low,close,preclose,volume,amount,turn,pctChg,isST'


def is_trading_day(date_str: str) -> bool:
    """检查是否为交易日：尝试查询上证指数当日数据"""
    rs = bs.query_history_k_data_plus(
        'sh.000001',
        'date,volume',
        start_date=date_str,
        end_date=date_str,
        frequency='d',
        adjustflag='2'
    )
    has_data = rs.error_code == '0' and rs.next()
    return has_data


def get_new_stocks(stock_list_path: Path):
    """检查是否有新上市的股票未在 stock_list 中"""
    rs = bs.query_stock_basic()
    current = {}
    while (rs.error_code == '0') & rs.next():
        row = rs.get_row_data()
        code = row[0]
        if code.startswith('sh.') or code.startswith('sz.'):
            current[code] = row[1]  # code → name

    # 读取已有列表
    existing_codes = set()
    if stock_list_path.exists():
        try:
            existing = pd.read_parquet(stock_list_path)
            existing_codes = set(existing['code'].tolist())
        except Exception:
            pass

    new_stocks = {k: v for k, v in current.items() if k not in existing_codes}
    if new_stocks:
        logger.info(f"发现 {len(new_stocks)} 只新上市标的")

    return new_stocks, current


def update_one_stock(stock_code: str, date_str: str) -> pd.DataFrame:
    """下载单只股票指定日期的K线数据"""
    try:
        rs = bs.query_history_k_data_plus(
            stock_code,
            KLINE_FIELDS,
            start_date=date_str,
            end_date=date_str,
            frequency='d',
            adjustflag='2'
        )

        if rs.error_code != '0':
            return pd.DataFrame()

        lines = []
        while rs.next():
            lines.append(rs.get_row_data())

        if not lines:
            return pd.DataFrame()

        df = pd.DataFrame(lines, columns=KLINE_FIELDS.split(','))
        numeric_cols = ['open', 'high', 'low', 'close', 'preclose',
                        'volume', 'amount', 'turn', 'pctChg']
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        df['date'] = pd.to_datetime(df['date'])
        df['code'] = stock_code.split('.')[1]
        df['isST'] = df['isST'].fillna('0')
        return df

    except Exception as e:
        logger.debug(f"更新 {stock_code} 失败: {e}")
        return pd.DataFrame()


def update_daily(data_dir: Path, date_str: str):
    """主函数：更新当日数据"""
    lg = bs.login()
    logger.info(f"BaoStock 登录: {lg.error_msg}")

    if lg.error_code != '0':
        raise RuntimeError(f"BaoStock 登录失败: {lg.error_msg}")

    try:
        # 1. 检查是否交易日
        if not is_trading_day(date_str):
            logger.info(f"{date_str} 非交易日，跳过更新")
            return

        logger.info(f"{date_str} 是交易日，开始更新")

        # 2. 检查新上市标的
        stock_list_path = data_dir / 'reference' / 'stock_list.parquet'
        new_stocks, current_stocks = get_new_stocks(stock_list_path)

        # 3. 获取需要更新的股票列表
        daily_dir = data_dir / 'daily'
        existing_files = set(f.stem for f in daily_dir.glob('*.parquet'))
        logger.info(f"已有 {len(existing_files)} 只标的的数据文件")

        # 4. 增量更新：对所有已存在的标的追加今日数据
        updated = 0
        skipped = 0
        start_time = time.time()

        # 合并已有代码和新代码
        all_codes = sorted(existing_files | {c.split('.')[1] for c in new_stocks})

        for i, code in enumerate(all_codes):
            # 判断交易所前缀
            if code.startswith('6') or code.startswith('5') or code.startswith('9'):
                baostock_code = f'sh.{code}'
            else:
                baostock_code = f'sz.{code}'

            df = update_one_stock(baostock_code, date_str)

            if df.empty:
                skipped += 1
                continue

            # 追加到已有 Parquet 文件
            filepath = daily_dir / f'{code}.parquet'
            if filepath.exists():
                existing = pd.read_parquet(filepath)
                df = pd.concat([existing, df], ignore_index=True)
                df = df.drop_duplicates(subset=['date'], keep='last')
                df = df.sort_values('date')

            df.to_parquet(filepath, index=False)
            updated += 1

            if (i + 1) % 500 == 0:
                logger.info(f"  更新进度: {i+1}/{len(all_codes)}")

            time.sleep(0.02)

        elapsed = time.time() - start_time
        logger.info(f"增量更新完成: 更新 {updated} 只, 跳过 {skipped} 只, 耗时 {elapsed:.0f} 秒")

        # 5. 更新标的列表
        if new_stocks:
            new_df = pd.DataFrame([
                {'code': k, 'name': v, 'exchange': 'SH' if k.startswith('sh.') else 'SZ',
                 'raw_code': k.split('.')[1]}
                for k, v in current_stocks.items()
            ])
            new_df.to_parquet(stock_list_path, index=False)
            new_df.to_csv(data_dir / 'reference' / 'stock_list.csv',
                          index=False, encoding='utf-8-sig')
            logger.info(f"标的列表已更新: {len(current_stocks)} 只")

    finally:
        bs.logout()
