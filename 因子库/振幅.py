"""
因子: 振幅 (amplitude)
N日振幅均值。
逻辑: 低振幅=低不确定性=稳健，REITs中振幅低往往意味着价格发现充分。
做多方向: False (ascending=False, 买低振幅=低不确定性)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': 'N日振幅均值。低振幅REITs价格发现更充分、不确定性更低，适合稳健配置。',
    '选股因子案例': ('amplitude', False, 20, 1),
    '过滤因子案例': ('amplitude', 20, 'rank:<=30', True),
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
    result = df['amplitude'].rolling(param).mean().to_frame(col_name)
    return result
