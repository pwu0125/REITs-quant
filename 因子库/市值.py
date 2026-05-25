"""
因子: 市值 (market_cap)
用收盘价作为市值代理（log处理）。
逻辑: 小市值效应，REITs中小市值往往有更高弹性。
做多方向: False (ascending=False, 买小市值=小盘效应)
注意: 理想情况下应使用 close * 总股本，但因子层面无法获取总股本，用close作为proxy。
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': '对数市值（以收盘价为代理）。REITs小盘效应：小市值REITs往往有更高弹性、更大修复空间。',
    '选股因子案例': ('market_cap', False, '原值', 1),
    '过滤因子案例': ('market_cap', '原值', 'rank:<=30', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 未使用
    col_name: 因子列名

    市值代理: np.log(close)
    如果有 total_shares 列则使用 close * total_shares
    """
    col_name = kwargs['col_name']
    if 'total_shares' in df.columns:
        market_cap = df['close'] * df['total_shares']
    elif 'turnover_rate' in df.columns and 'vol' in df.columns:
        # 流通市值近似: close * vol / turnover_rate * 100 (turnover_rate是百分比)
        # 但vol也依赖股本，这里简化处理
        market_cap = df['close']
    else:
        market_cap = df['close']

    result = np.log(market_cap).to_frame(col_name)
    return result
