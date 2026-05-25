"""
因子: 波动率 (volatility)
N日收益率波动率（标准差）。
逻辑: 低波动REITs更稳定，买低波动的。
做多方向: True (ascending, 买低波动=做多方向False)

注意: FA_INTRO中 ascending=True 表示因子值越大越做多。
这里因子是波动率，买低波意味着 ascending=False 才是正确的。
但为了与其他因子一致，我们将因子值取负数或反转。
此处保持原始波动率值，由调用方根据 ascending 参数决定方向。
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': 'N日收益率波动率（标准差）。REITs中低波动往往伴随稳健现金流，低波动REITs有溢价。',
    '选股因子案例': ('volatility', False, 20, 1),
    '过滤因子案例': ('volatility', 20, 'rank:<=30', True),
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
    result = df['close'].pct_change().rolling(param).std().to_frame(col_name)
    return result
