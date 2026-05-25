# -*- coding: utf-8 -*-
"""
单因子 IC (Information Coefficient) 分析工具
============================================
计算单个因子在不同调仓周期下的 Rank IC，并输出统计结果。

用法:
    python tools/tool1_单因子IC.py --factor 贴水率 --hold_period W
    python tools/tool1_单因子IC.py --factor 贴水率 --param 20 --hold_period W
    python tools/tool1_单因子IC.py --factor 波动率 --param 20 --hold_period M --start 2022-01-01 --end 2026-05-25

输出:
    - IC 均值 (Mean IC)
    - ICIR (IC / IC标准差)
    - |IC| > 0.02 的比例
    - 各期 IC 时间序列 (CSV)
"""

import argparse
import os
import sys

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import pandas as pd
import numpy as np

from core.data_center import load_reits_data
from core.factor_engine import load_factors_from_library, compute_factors, rank_stocks
import config


def compute_factor_ic(df, factor_name, factor_col, forward_col, hold_period):
    """
    计算因子 Rank IC。

    参数
    ----
    df: DataFrame, 含因子列和 forward_col
    factor_col: str, 因子列名
    forward_col: str, 未来收益列名
    hold_period: str, 调仓周期 ('D','W','M')

    返回
    ----
    ic_series: Series, 各期 IC 值
    """
    ic_values = []

    if hold_period == 'D':
        resample_rule = 'D'
    elif hold_period == 'W':
        resample_rule = 'W-FRI'  # 周五换仓
    elif hold_period == 'M':
        resample_rule = 'M'
    else:
        resample_rule = hold_period

    for _period, period_df in df.groupby(pd.Grouper(freq=resample_rule, key='trade_date')):
        if len(period_df) < 5:
            continue

        valid = period_df[[factor_col, forward_col]].dropna()
        if len(valid) < 5:
            continue

        ic = valid[factor_col].corr(valid[forward_col], method='spearman')
        ic_values.append(ic)

    return pd.Series(ic_values)


def main():
    parser = argparse.ArgumentParser(
        description='REITs 单因子 IC 分析工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        '--factor', type=str, required=True,
        help='因子名称 (如: 贴水率, 波动率, 动量)'
    )
    parser.add_argument(
        '--param', type=str, default='',
        help='因子参数 (如: 20, 表示20日)'
    )
    parser.add_argument(
        '--hold_period', type=str, default='W',
        choices=['D', 'W', 'M'],
        help='调仓周期 (默认: W)'
    )
    parser.add_argument(
        '--start', type=str, default=None,
        help='起始日期 (默认使用 config.start_date)'
    )
    parser.add_argument(
        '--end', type=str, default=None,
        help='结束日期 (默认使用 config.end_date)'
    )
    args = parser.parse_args()

    # 时间范围
    start_date = args.start or config.start_date
    end_date = args.end or config.end_date

    print("=" * 60)
    print("       REITs 单因子 IC 分析")
    print("=" * 60)
    print(f"  因子:       {args.factor}")
    print(f"  参数:       {args.param or '默认'}")
    print(f"  调仓周期:   {args.hold_period}")
    print(f"  时间范围:   {start_date} ~ {end_date}")
    print()

    # ----------------------------------------------------------------
    # Step 1: 加载数据
    # ----------------------------------------------------------------
    print("[1/4] 加载 REITs 行情数据...")
    df = load_reits_data(config.data_dir, start_date, end_date)
    print(f"      数据加载完成: {df['ts_code'].nunique()} 只 REITs, {len(df)} 行")

    # ----------------------------------------------------------------
    # Step 2: 计算因子
    # ----------------------------------------------------------------
    print(f"[2/4] 计算因子: {args.factor}...")
    factor_modules = load_factors_from_library(config.factor_dir)

    if args.factor not in factor_modules:
        available = list(factor_modules.keys())
        print(f"  [错误] 因子 '{args.factor}' 不在因子库中!")
        print(f"  可用因子: {available}")
        sys.exit(1)

    # 只计算目标因子
    target_module = {args.factor: factor_modules[args.factor]}
    df = compute_factors(df, target_module)

    # 因子列名
    factor_col = args.factor if not args.param else f"{args.factor}_{args.param}"
    if factor_col not in df.columns:
        # 尝试其他可能的列名
        possible_cols = [c for c in df.columns if args.factor in c]
        if possible_cols:
            factor_col = possible_cols[0]
            print(f"      因子列名: {factor_col}")
        else:
            print(f"  [错误] 无法找到因子列! 现有列: {list(df.columns)}")
            sys.exit(1)

    print(f"      因子列: {factor_col}, 有效值: {df[factor_col].notna().sum()}")

    # ----------------------------------------------------------------
    # Step 3: 准备未来收益（用于 IC 计算）
    # ----------------------------------------------------------------
    print("[3/4] 计算未来收益...")
    df = df.sort_values(['ts_code', 'trade_date']).reset_index(drop=True)

    # 按 hold_period 映射到实际天数
    period_days = {'D': 1, 'W': 5, 'M': 21}
    fwd_days = period_days.get(args.hold_period, 5)

    df['forward_return'] = df.groupby('ts_code')['close'].transform(
        lambda x: x.shift(-fwd_days) / x - 1
    )

    # ----------------------------------------------------------------
    # Step 4: 计算 IC 并输出统计
    # ----------------------------------------------------------------
    print("[4/4] 计算 Rank IC...")
    ic_series = compute_factor_ic(df, args.factor, factor_col, 'forward_return', args.hold_period)

    # 统计指标
    mean_ic = ic_series.mean()
    std_ic = ic_series.std()
    icir = mean_ic / std_ic if std_ic > 0 else 0
    ic_positive_ratio = (ic_series > 0).mean()
    ic_above_002 = (ic_series.abs() > 0.02).mean()

    print("\n" + "=" * 60)
    print("              IC 分 析 结 果")
    print("=" * 60)
    print(f"  因子:         {args.factor} ({args.param or '默认参数'})")
    print(f"  观察期数:     {len(ic_series)}")
    print(f"  Mean IC:      {mean_ic:.4f}")
    print(f"  IC Std:       {std_ic:.4f}")
    print(f"  ICIR:         {icir:.4f}")
    print(f"  IC > 0 比例:  {ic_positive_ratio:.2%}")
    print(f"  |IC| > 0.02:  {ic_above_002:.2%}")

    # 保存结果
    os.makedirs(config.analysis_dir, exist_ok=True)
    param_suffix = f"_{args.param}" if args.param else ""
    output_path = os.path.join(
        config.analysis_dir,
        f"单因子IC_{args.factor}{param_suffix}_{args.hold_period}.csv"
    )

    result_df = pd.DataFrame({
        'period': range(1, len(ic_series) + 1),
        'ic': ic_series.values,
    })
    result_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"\n  IC 时间序列已保存至: {output_path}")


if __name__ == '__main__':
    main()
