"""
因子: 贴水率 (discount_rate)
REITs核心因子，折溢价本身。
逻辑: NAV锚定→均值回复，深度折价REITs有修复空间。
做多方向: True (ascending, 买贴水率高的=深度折价)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': '贴水率本身，REITs核心锚定因子。折价越深（贴水率越高），NAV均值回复带来的修复空间越大。',
    '选股因子案例': ('discount_rate', True, '原值', 1),
    '过滤因子案例': ('discount_rate', '原值', 'rank:>=70', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 未使用
    col_name: 因子列名
    """
    col_name = kwargs['col_name']
    result = df[['discount_rate']].copy()
    result.columns = [col_name]
    return result
