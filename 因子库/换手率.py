"""
因子: 换手率 (turnover)
N日换手率均值。
逻辑: 低换手=流动性溢价，REITs中低换手往往意味着机构长期持有。
做多方向: False (ascending=False, 买低换手=流动性溢价)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': 'N日换手率均值。低换手率REITs往往被机构长期持有，存在流动性溢价；高换手可能伴随短期炒作风险。',
    '选股因子案例': ('turnover', False, 20, 1),
    '过滤因子案例': ('turnover', 20, 'rank:<=30', True),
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
    result = df['turnover_rate'].rolling(param).mean().to_frame(col_name)
    return result
