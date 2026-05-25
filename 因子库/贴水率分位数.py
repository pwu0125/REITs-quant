"""
因子: 贴水率分位数 (discount_percentile)
贴水率在滚动窗口内的分位数排名（0~1）。
逻辑: 排名越高=折价越深=相对配置价值越高。
做多方向: True (ascending, 买贴水率分位数高的=相对折价深的)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': '贴水率在全市场的滚动分位数排名。衡量REIT在当前截面中的相对折价程度，排名越高折价越深。',
    '选股因子案例': ('discount_percentile', True, 60, 1),
    '过滤因子案例': ('discount_percentile', 60, 'rank:>=70', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 滚动窗口天数 (默认60)
    col_name: 因子列名
    """
    col_name = kwargs['col_name']
    if param is None:
        param = 60
    result = df['discount_rate'].rolling(param).rank(pct=True).to_frame(col_name)
    return result
