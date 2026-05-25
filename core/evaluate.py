"""
REITs 策略评价模块
从净值序列计算各类评价指标
"""
import pandas as pd
import numpy as np


def calculate_metrics(nav: pd.Series, risk_free_rate: float = 0.03) -> dict:
    """
    从净值序列计算评价指标

    参数
    ----
    nav : pd.Series
        净值序列，index 为日期（datetime），values 为净值
    risk_free_rate : float
        无风险利率，默认 0.03（3%）

    返回
    ----
    dict
        包含以下指标:
        - total_return: 总收益率
        - annual_return: 年化收益率（假设252交易日）
        - annual_volatility: 年化波动率
        - sharpe: 夏普比率
        - max_drawdown: 最大回撤
        - calmar: 年化收益 / 最大回撤
        - win_rate: 日胜率
        - win_ratio: 盈亏比（平均盈利 / 平均亏损的绝对值）
    """
    if nav.empty or len(nav) < 2:
        return {
            "total_return": 0.0,
            "annual_return": 0.0,
            "annual_volatility": 0.0,
            "sharpe": 0.0,
            "max_drawdown": 0.0,
            "calmar": 0.0,
            "win_rate": 0.0,
            "win_ratio": 0.0,
        }

    # 确保按日期排序
    nav = nav.sort_index()

    # 日收益率
    daily_returns = nav.pct_change().dropna()

    # ---- 总收益率 ----
    total_return = (nav.iloc[-1] / nav.iloc[0]) - 1

    # ---- 年化收益率 ----
    n_days = len(daily_returns)
    if n_days == 0:
        annual_return = 0.0
    else:
        # 计算日平均收益率，年化
        years = n_days / 252
        if years > 0:
            annual_return = (1 + total_return) ** (1 / years) - 1
        else:
            annual_return = 0.0

    # ---- 年化波动率 ----
    if n_days < 2:
        annual_volatility = 0.0
    else:
        daily_std = daily_returns.std(ddof=1)
        annual_volatility = daily_std * np.sqrt(252)

    # ---- 夏普比率 ----
    if annual_volatility == 0 or n_days < 2:
        sharpe = 0.0
    else:
        excess_return = annual_return - risk_free_rate
        sharpe = excess_return / annual_volatility

    # ---- 最大回撤 ----
    cumulative_max = nav.expanding().max()
    drawdowns = (nav - cumulative_max) / cumulative_max
    max_drawdown = drawdowns.min()
    # max_drawdown 是负值，取绝对值
    max_dd_value = abs(max_drawdown)

    # ---- Calmar比率 ----
    if max_dd_value == 0:
        calmar = 0.0
    else:
        calmar = annual_return / max_dd_value

    # ---- 日胜率 ----
    if len(daily_returns) == 0:
        win_rate = 0.0
    else:
        win_days = (daily_returns > 0).sum()
        win_rate = win_days / len(daily_returns)

    # ---- 盈亏比 ----
    positive_returns = daily_returns[daily_returns > 0]
    negative_returns = daily_returns[daily_returns < 0]

    if len(negative_returns) == 0:
        win_ratio = np.inf if len(positive_returns) > 0 else 0.0
    elif len(positive_returns) == 0:
        win_ratio = 0.0
    else:
        avg_win = positive_returns.mean()
        avg_loss = abs(negative_returns.mean())
        win_ratio = avg_win / avg_loss if avg_loss != 0 else 0.0

    return {
        "total_return": total_return,
        "annual_return": annual_return,
        "annual_volatility": annual_volatility,
        "sharpe": sharpe,
        "max_drawdown": max_dd_value,
        "calmar": calmar,
        "win_rate": win_rate,
        "win_ratio": win_ratio,
    }
