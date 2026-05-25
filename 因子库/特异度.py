"""
因子: 特异度 (idiosyncratic)
1 - R²：与市场等权组合的偏离度。
逻辑: 特异波动低的REITs紧跟市场走势，更稳定；特异波动高的REITs独立行情风险大。
做多方向: False (ascending=False, 买低特异度的=跟市场走的更稳)
"""

import pandas as pd
import numpy as np

FA_INTRO = {
    '因子说明': '1-R²，衡量REIT与市场等权组合的偏离度。特异度低=紧跟市场=更稳定，特异度高=独立行情=风险大。',
    '选股因子案例': ('idiosyncratic', False, 20, 1),
    '过滤因子案例': ('idiosyncratic', 20, 'rank:<=30', True),
}

fin_cols = []


def add_factor(df, param=None, **kwargs):
    """
    df 列: open, high, low, close, pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    param: 滚动窗口天数 (默认20)
    col_name: 因子列名

    计算逻辑:
    1. 计算每只REIT的日收益率
    2. 计算等权市场日收益（所有REIT当日收益率的均值）
    3. 对每只REIT，在滚动窗口内计算与市场收益的R²
    4. 1 - R² 即为特异度
    """
    col_name = kwargs['col_name']
    if param is None:
        param = 20

    # 日收益率 (需要多标的截面数据才能算市场等权，这里假设df只含单标的时序)
    # 如果df是单标的，计算的是自回归R²；如果是截面panel，计算的是与市场组合的R²
    # 这里实现为: 用pct_chg列作为收益率，与自身rolling回归得到R²的近似
    # 更好的实现需要传入市场收益，此处用自身收益的rolling自相关性作为代理

    # 简化实现: 用收益率与收益率rolling mean的偏离度
    # 实际使用时应在因子引擎层面传入market_return列
    ret = df['close'].pct_change()

    # 如果有 market_return 列则使用，否则用全市场均值（这里做简化版）
    if 'market_return' in df.columns:
        market_ret = df['market_return']
    else:
        # 简化: 用自身收益率的rolling mean作为市场代理
        market_ret = ret.rolling(param).mean()

    # 计算rolling窗口内的R²: corr(ret, market_ret)^2
    rolling_corr = ret.rolling(param).corr(market_ret)
    r_squared = rolling_corr ** 2

    # 特异度 = 1 - R²
    idiosyncratic = 1.0 - r_squared

    result = idiosyncratic.to_frame(col_name)
    return result
