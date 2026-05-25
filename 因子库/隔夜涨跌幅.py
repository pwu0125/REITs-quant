"""
因子: 隔夜涨跌幅 (overnight_ret)
隔夜收益率: (open - pre_close) / pre_close。
逻辑: 隔夜低开→日内可能有修复行情。
做多方向: False (ascending=False, 买隔夜低开的=反转机会)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': '隔夜收益率：(今开 - 昨收) / 昨收。隔夜低开往往伴随日内修复，低开幅度越大，反转概率越高。',
    '选股因子案例': ('overnight_ret', False, '原值', 1),
    '过滤因子案例': ('overnight_ret', '原值', 'rank:<=30', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 未使用
    col_name: 因子列名
    """
    col_name = kwargs['col_name']
    result = ((df['open'] - df['pre_close']) / df['pre_close']).to_frame(col_name)
    return result
