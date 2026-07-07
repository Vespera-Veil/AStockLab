"""
backtrader Strategy 子类：可配置的信号驱动策略

支持:
- 买入/卖出信号独立选择 (A/B/C类任意组合)
- AND/OR 组合逻辑
- 持仓天数上限
- 止盈止损
- 只做多 (A股暂不支持做空)
"""
import backtrader as bt
import pandas as pd


class SignalStrategy(bt.Strategy):
    """
    通用信号驱动策略

    params = dict(
        # 信号选择
        buy_signal='volume_shrink_bottom',   # 买入信号名
        sell_signal='volume_surge_top',      # 卖出信号名

        # 买入信号参数 (根据信号类型不同)
        buy_params={},
        # 卖出信号参数
        sell_params={},

        # 组合逻辑
        buy_logic='AND',  # 多个买入条件时: AND 或 OR
        sell_logic='OR',  # 多个卖出条件时: AND 或 OR

        # 风控
        max_hold_days=0,      # 最大持仓天数，0=不限
        stop_loss=-0.10,      # 止损线，-0.10 = -10%
        take_profit=0.30,     # 止盈线，0.30 = +30%

        # 调试
        verbose=False,
    )
    """

    def __init__(self):
        self.order = None
        self.buy_date = None
        self.hold_days = 0
        self.trade_count = 0
        self.buy_signals_days = 0
        self.sell_signals_days = 0

    def log(self, txt):
        if self.p.verbose:
            dt = self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} {txt}')

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status == order.Completed:
            if order.isbuy():
                self.log(f'BUY  {order.executed.price:.2f} x {order.executed.size}')
                self.buy_date = self.datas[0].datetime.date(0)
                self.hold_days = 0
            else:
                profit_pct = (order.executed.price / self.buyprice - 1) * 100
                self.log(f'SELL {order.executed.price:.2f} x {order.executed.size} '
                         f'P/L: {profit_pct:+.2f}%')
                self.trade_count += 1
                self.buy_date = None
            self.order = None

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f'Order rejected/canceled: {order.status}')
            self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            self.log(f'TRADE CLOSED  Gross:{trade.pnl:.2f}  Net:{trade.pnlcomm:.2f}')

    def next(self):
        # 有未完成订单，等待
        if self.order:
            return

        # 计算持仓天数
        if self.buy_date:
            current_date = self.datas[0].datetime.date(0)
            self.hold_days = (current_date - self.buy_date).days

        # ============================================
        # 有持仓 → 检查卖出条件
        # ============================================
        if self.position:
            # 1. 止损检查
            if self.p.stop_loss:
                current_loss = (self.data.close[0] / self.buyprice - 1)
                if current_loss <= self.p.stop_loss:
                    self.log(f'止损触发: {current_loss:.2%}')
                    self.order = self.sell()
                    return

            # 2. 止盈检查
            if self.p.take_profit:
                current_gain = (self.data.close[0] / self.buyprice - 1)
                if current_gain >= self.p.take_profit:
                    self.log(f'止盈触发: {current_gain:.2%}')
                    self.order = self.sell()
                    return

            # 3. 持仓天数超限
            if self.p.max_hold_days > 0 and self.hold_days >= self.p.max_hold_days:
                self.log(f'持仓天数超限 ({self.hold_days}天)')
                self.order = self.sell()
                return

            # 4. 卖出信号
            if self._check_signal('sell'):
                self.sell_signals_days += 1
                self.log(f'卖出信号触发')
                self.order = self.sell()
                return

        # ============================================
        # 无持仓 → 检查买入条件
        # ============================================
        else:
            if self._check_signal('buy'):
                self.buy_signals_days += 1
                self.log(f'买入信号触发')
                size = int(self.broker.getcash() / self.data.close[0] / 100) * 100
                if size > 0:
                    self.order = self.buy(size=size)

    def _check_signal(self, direction: str) -> bool:
        """
        检查指定方向的信号是否触发
        从预计算的信号列中读取当日值
        """
        signal_name = self.p.buy_signal if direction == 'buy' else self.p.sell_signal
        col_name = f'signal_{direction}_{signal_name}'

        # 从 lines 中读取
        if hasattr(self, col_name):
            value = getattr(self, col_name)[0]
            return value > 0

        return False
