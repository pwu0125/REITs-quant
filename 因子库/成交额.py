"""
因子: 成交额 (amount)
N日成交额均值。
逻辑: 低成交额=流动性溢价，类似换手率因子。
做多方向: False (ascending=False, 买低成交额=流动性溢价)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': 'N日成交额均值。低成交额REITs存在流动性溢价，但需注意极端低成交可能伴随流动性风险。',
    '选股因子案例': ('amount', False, 20, 1),
    '过滤因子案例': ('amount', 20, 'rank:<=30', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 窗口天数 (默认20)
    col_name: 因子列名
    """
    col_name = kwargs['col_name']
    if param is None:
        param = 20
    result = df['amount'].rolling(param).mean().to_frame(col_name)
    return result
