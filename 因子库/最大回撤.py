"""
因子: 最大回撤 (max_drawdown)
N日内最大回撤。
逻辑: 回撤大的REITs可能存在超跌反弹机会（均值回复）。
做多方向: False (ascending=False, 买回撤大的=超跌反弹)

注意: 最大回撤是负数（或接近0），回撤越大值越负。
ascending=False 意味着买因子值小的（即回撤大的），符合超跌反弹逻辑。
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': 'N日内最大回撤。最大回撤衡量从N日内最高点到当前的最大跌幅，回撤越大超跌反弹潜力越高。',
    '选股因子案例': ('max_drawdown', False, 20, 1),
    '过滤因子案例': ('max_drawdown', 20, 'rank:<=30', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 窗口天数 (默认20)
    col_name: 因子列名

    最大回撤计算:
    1. rolling_max: N日内最高收盘价
    2. drawdown: close / rolling_max - 1 (负数，范围[-1, 0])
    3. max_drawdown: rolling min of drawdown (即最深跌幅)
    """
    col_name = kwargs['col_name']
    if param is None:
        param = 20

    rolling_max = df['close'].rolling(param).max()
    drawdown = df['close'] / rolling_max - 1.0
    max_dd = drawdown.rolling(param).min()

    result = max_dd.to_frame(col_name)
    return result
