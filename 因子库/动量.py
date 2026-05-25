"""
因子: 动量 (momentum)
N日价格动量（累计收益率）。
逻辑: 短窗口(5/10日)做反转（买低动量），中长窗口(20/60日)做动量（买高动量）。
做多方向: 短窗口False（反转），长窗口True（动量）
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': 'N日价格累计收益率。短窗口(5/10日)做反转效应（买低动量），中长窗口(20/60日)做动量效应（买高动量）。',
    '选股因子案例': ('momentum', False, 10, 1),
    '过滤因子案例': ('momentum', 10, 'rank:<=30', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 窗口天数 (默认10)
    col_name: 因子列名
    """
    col_name = kwargs['col_name']
    if param is None:
        param = 10
    result = df['close'].pct_change(param).to_frame(col_name)
    return result
