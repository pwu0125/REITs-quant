"""
因子: 贴水率变化 (discount_change)
贴水率的N日变化量。
逻辑: 贴水率扩大=折价更深=买入机会，贴水率缩小=折价修复=卖出/止盈。
做多方向: True (ascending, 买贴水率扩大的=折价加深)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': '贴水率的N日变化。贴水率扩大意味着折价加深，可能迎来均值修复；贴水率缩小意味着折价修复已在进行。',
    '选股因子案例': ('discount_change', True, 10, 1),
    '过滤因子案例': ('discount_change', 10, 'rank:>=70', True),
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
    result = df['discount_rate'].diff(param).to_frame(col_name)
    return result
