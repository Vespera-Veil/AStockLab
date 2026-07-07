"""
信号系统：A/B/C 三类技术信号
每个信号返回 bool Series，True = 信号触发

A类 · 量价信号 (Volume-Price)
B类 · 趋势信号 (Trend: MA, MACD)
C类 · 极端值信号 (Extreme: RSI, Bollinger, KDJ)
"""
import pandas as pd
import numpy as np


# ============================================================
# 工具函数
# ============================================================

def rolling_min(series, window):
    """滚动最小值"""
    return series.rolling(window=window).min()

def rolling_max(series, window):
    """滚动最大值"""
    return series.rolling(window=window).max()

def rolling_mean(series, window):
    """滚动均值"""
    return series.rolling(window=window).mean()

def rolling_std(series, window):
    """滚动标准差"""
    return series.rolling(window=window).std()


# ============================================================
# A类 · 量价信号
# ============================================================

def signal_volume_shrink_bottom(df: pd.DataFrame,
                                 shrink_ratio: float = 0.5,
                                 vol_window: int = 20,
                                 price_window: int = 5,
                                 price_stop_pct: float = 0.02) -> pd.Series:
    """
    缩量下跌企稳 → 买入信号

    条件:
    1. 当日成交量 < 过去 vol_window 日均量的 shrink_ratio 倍 (缩量)
    2. 过去 price_window 日股价在下跌 (累计跌幅 > 0)
    3. 最近2日涨跌幅在 ±price_stop_pct 以内 (企稳)

    返回: bool Series, True = 买入信号
    """
    avg_vol = df['volume'].rolling(window=vol_window).mean()
    is_shrink = df['volume'] < (avg_vol * shrink_ratio)

    cum_return = df['close'].pct_change(price_window)
    is_falling = cum_return < 0

    recent_change = df['close'].pct_change(2).abs()
    is_stable = recent_change < price_stop_pct

    return is_shrink & is_falling & is_stable


def signal_volume_surge_top(df: pd.DataFrame,
                             surge_ratio: float = 2.0,
                             vol_window: int = 20,
                             price_rise_pct: float = 0.03) -> pd.Series:
    """
    放量大涨见顶 → 卖出信号

    条件:
    1. 当日成交量 > 过去 vol_window 日均量的 surge_ratio 倍 (放量)
    2. 当日涨幅 > price_rise_pct (大涨)

    返回: bool Series, True = 卖出信号
    """
    avg_vol = df['volume'].rolling(window=vol_window).mean()
    is_surge = df['volume'] > (avg_vol * surge_ratio)

    daily_return = df['close'].pct_change()
    is_rising_big = daily_return > price_rise_pct

    return is_surge & is_rising_big


def signal_volume_dry_breakout(df: pd.DataFrame,
                                dry_ratio: float = 0.3,
                                vol_window: int = 60,
                                price_break_pct: float = 0.02) -> pd.Series:
    """
    地量横盘突破 → 买入信号

    条件:
    1. 成交量缩至 vol_window 日最低附近 (dry_ratio 以内)
    2. 股价向上突破横盘区间

    返回: bool Series
    """
    min_vol = df['volume'].rolling(window=vol_window).min()
    is_dry = df['volume'] < (min_vol * (1 + dry_ratio))

    # 横盘: 过去20日振幅 < 10%
    high_20 = df['high'].rolling(window=20).max()
    low_20 = df['low'].rolling(window=20).min()
    is_range = (high_20 / low_20 - 1) < 0.10

    # 突破: 当日涨 > price_break_pct
    is_breakout = df['close'].pct_change() > price_break_pct

    return is_dry & is_range & is_breakout


def signal_heavy_volume_stall(df: pd.DataFrame,
                               heavy_ratio: float = 3.0,
                               vol_window: int = 20,
                               price_stall_pct: float = 0.01) -> pd.Series:
    """
    天量滞涨 → 卖出信号

    条件:
    1. 成交量是 vol_window 均量的 heavy_ratio 倍 (天量)
    2. 但涨幅很小 (滞涨，涨幅 < price_stall_pct 或下跌)

    返回: bool Series
    """
    avg_vol = df['volume'].rolling(window=vol_window).mean()
    is_heavy = df['volume'] > (avg_vol * heavy_ratio)

    daily_return = df['close'].pct_change()
    is_stalling = daily_return < price_stall_pct

    return is_heavy & is_stalling


# ============================================================
# B类 · 趋势信号 (均线 & MACD)
# ============================================================

def signal_ma_golden_cross(df: pd.DataFrame,
                            fast: int = 5,
                            slow: int = 20) -> pd.Series:
    """
    均线金叉 → 买入信号
    快速均线上穿慢速均线
    """
    ma_fast = df['close'].rolling(window=fast).mean()
    ma_slow = df['close'].rolling(window=slow).mean()

    # 今日快线在慢线上方，昨日快线在慢线下方
    cross_up = (ma_fast > ma_slow) & (ma_fast.shift(1) <= ma_slow.shift(1))
    return cross_up


def signal_ma_death_cross(df: pd.DataFrame,
                           fast: int = 5,
                           slow: int = 20) -> pd.Series:
    """
    均线死叉 → 卖出信号
    快速均线下穿慢速均线
    """
    ma_fast = df['close'].rolling(window=fast).mean()
    ma_slow = df['close'].rolling(window=slow).mean()

    cross_down = (ma_fast < ma_slow) & (ma_fast.shift(1) >= ma_slow.shift(1))
    return cross_down


def signal_macd_golden_cross(df: pd.DataFrame,
                              fast: int = 12,
                              slow: int = 26,
                              signal: int = 9) -> pd.Series:
    """
    MACD 金叉 → 买入信号
    DIF 上穿 DEA
    """
    ema_fast = df['close'].ewm(span=fast, adjust=False).mean()
    ema_slow = df['close'].ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()

    cross_up = (dif > dea) & (dif.shift(1) <= dea.shift(1))
    return cross_up


def signal_macd_death_cross(df: pd.DataFrame,
                             fast: int = 12,
                             slow: int = 26,
                             signal: int = 9) -> pd.Series:
    """
    MACD 死叉 → 卖出信号
    DIF 下穿 DEA
    """
    ema_fast = df['close'].ewm(span=fast, adjust=False).mean()
    ema_slow = df['close'].ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()

    cross_down = (dif < dea) & (dif.shift(1) >= dea.shift(1))
    return cross_down


def signal_ma_bullish_alignment(df: pd.DataFrame,
                                 short: int = 5,
                                 mid: int = 20,
                                 long: int = 60) -> pd.Series:
    """
    均线多头排列 → 买入/持有信号
    短期 > 中期 > 长期
    """
    ma_s = df['close'].rolling(window=short).mean()
    ma_m = df['close'].rolling(window=mid).mean()
    ma_l = df['close'].rolling(window=long).mean()

    return (ma_s > ma_m) & (ma_m > ma_l)


# ============================================================
# C类 · 极端值信号 (RSI, Bollinger, KDJ)
# ============================================================

def signal_rsi_oversold(df: pd.DataFrame,
                         period: int = 14,
                         threshold: float = 30) -> pd.Series:
    """
    RSI 超卖 → 买入信号
    RSI < threshold (默认30)
    """
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    return rsi < threshold


def signal_rsi_overbought(df: pd.DataFrame,
                           period: int = 14,
                           threshold: float = 70) -> pd.Series:
    """
    RSI 超买 → 卖出信号
    RSI > threshold (默认70)
    """
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    return rsi > threshold


def signal_bollinger_lower(df: pd.DataFrame,
                            period: int = 20,
                            std_dev: float = 2.0) -> pd.Series:
    """
    布林带下轨 → 买入信号
    收盘价触及或跌破下轨
    """
    ma = df['close'].rolling(window=period).mean()
    std = df['close'].rolling(window=period).std()
    lower = ma - std_dev * std

    return df['close'] <= lower


def signal_bollinger_upper(df: pd.DataFrame,
                            period: int = 20,
                            std_dev: float = 2.0) -> pd.Series:
    """
    布林带上轨 → 卖出信号
    收盘价触及或突破上轨
    """
    ma = df['close'].rolling(window=period).mean()
    std = df['close'].rolling(window=period).std()
    upper = ma + std_dev * std

    return df['close'] >= upper


def signal_kdj_oversold(df: pd.DataFrame,
                         n: int = 9,
                         j_threshold: float = 0) -> pd.Series:
    """
    KDJ J值超卖 → 买入信号
    J < j_threshold (默认0，即进入负值区)
    """
    low_n = df['low'].rolling(window=n).min()
    high_n = df['high'].rolling(window=n).max()

    rsv = (df['close'] - low_n) / (high_n - low_n).replace(0, np.nan) * 100

    k = rsv.ewm(com=2, adjust=False).mean()
    d = k.ewm(com=2, adjust=False).mean()
    j = 3 * k - 2 * d

    return j < j_threshold


def signal_kdj_overbought(df: pd.DataFrame,
                           n: int = 9,
                           j_threshold: float = 100) -> pd.Series:
    """
    KDJ J值超买 → 卖出信号
    J > j_threshold (默认100)
    """
    low_n = df['low'].rolling(window=n).min()
    high_n = df['high'].rolling(window=n).max()

    rsv = (df['close'] - low_n) / (high_n - low_n).replace(0, np.nan) * 100

    k = rsv.ewm(com=2, adjust=False).mean()
    d = k.ewm(com=2, adjust=False).mean()
    j = 3 * k - 2 * d

    return j > j_threshold


# ============================================================
# 信号注册表
# ============================================================

BUY_SIGNALS = {
    # A类 · 量价信号
    'volume_shrink_bottom': {
        'func': signal_volume_shrink_bottom,
        'category': 'A',
        'description': '缩量下跌企稳 → 买入',
        'params': {
            'shrink_ratio': (0.3, 0.4, 0.5, 0.6, 0.7),
            'vol_window': (10, 20, 30),
            'price_window': (3, 5, 10),
            'price_stop_pct': (0.01, 0.02, 0.03),
        }
    },
    'volume_dry_breakout': {
        'func': signal_volume_dry_breakout,
        'category': 'A',
        'description': '地量横盘突破 → 买入',
        'params': {
            'dry_ratio': (0.3, 0.5, 0.7),
            'vol_window': (30, 60, 120),
            'price_break_pct': (0.01, 0.02, 0.03),
        }
    },
    # B类 · 趋势信号
    'ma_golden_cross': {
        'func': signal_ma_golden_cross,
        'category': 'B',
        'description': '均线金叉 → 买入',
        'params': {
            'fast': (5, 10, 20),
            'slow': (20, 30, 60),
        }
    },
    'macd_golden_cross': {
        'func': signal_macd_golden_cross,
        'category': 'B',
        'description': 'MACD金叉 → 买入',
        'params': {
            'fast': (12,),
            'slow': (26,),
            'signal': (9,),
        }
    },
    # C类 · 极端值信号
    'rsi_oversold': {
        'func': signal_rsi_oversold,
        'category': 'C',
        'description': 'RSI超卖 → 买入',
        'params': {
            'period': (14,),
            'threshold': (20, 25, 30, 35, 40),
        }
    },
    'bollinger_lower': {
        'func': signal_bollinger_lower,
        'category': 'C',
        'description': '布林带下轨 → 买入',
        'params': {
            'period': (20,),
            'std_dev': (2.0, 2.5),
        }
    },
    'kdj_oversold': {
        'func': signal_kdj_oversold,
        'category': 'C',
        'description': 'KDJ超卖 → 买入',
        'params': {
            'n': (9,),
            'j_threshold': (0, -5, -10),
        }
    },
}

SELL_SIGNALS = {
    # A类 · 量价信号
    'volume_surge_top': {
        'func': signal_volume_surge_top,
        'category': 'A',
        'description': '放量大涨见顶 → 卖出',
        'params': {
            'surge_ratio': (1.5, 2.0, 2.5, 3.0),
            'vol_window': (10, 20, 30),
            'price_rise_pct': (0.02, 0.03, 0.05),
        }
    },
    'heavy_volume_stall': {
        'func': signal_heavy_volume_stall,
        'category': 'A',
        'description': '天量滞涨 → 卖出',
        'params': {
            'heavy_ratio': (2.0, 3.0, 4.0),
            'vol_window': (10, 20, 30),
            'price_stall_pct': (0.0, 0.01, 0.02),
        }
    },
    # B类 · 趋势信号
    'ma_death_cross': {
        'func': signal_ma_death_cross,
        'category': 'B',
        'description': '均线死叉 → 卖出',
        'params': {
            'fast': (5, 10, 20),
            'slow': (20, 30, 60),
        }
    },
    'macd_death_cross': {
        'func': signal_macd_death_cross,
        'category': 'B',
        'description': 'MACD死叉 → 卖出',
        'params': {
            'fast': (12,),
            'slow': (26,),
            'signal': (9,),
        }
    },
    # C类 · 极端值信号
    'rsi_overbought': {
        'func': signal_rsi_overbought,
        'category': 'C',
        'description': 'RSI超买 → 卖出',
        'params': {
            'period': (14,),
            'threshold': (65, 70, 75, 80),
        }
    },
    'bollinger_upper': {
        'func': signal_bollinger_upper,
        'category': 'C',
        'description': '布林带上轨 → 卖出',
        'params': {
            'period': (20,),
            'std_dev': (2.0, 2.5),
        }
    },
    'kdj_overbought': {
        'func': signal_kdj_overbought,
        'category': 'C',
        'description': 'KDJ超买 → 卖出',
        'params': {
            'n': (9,),
            'j_threshold': (95, 100, 105),
        }
    },
}
