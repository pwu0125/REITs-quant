# -*- coding: utf-8 -*-
"""
因子相关性分析工具
==================
计算多个因子之间的 Spearman 秩相关系数矩阵，输出文本形式热力图和 CSV。

用法:
    python tools/tool2_因子相关性.py
    python tools/tool2_因子相关性.py --factors 贴水率,波动率,动量,贴水率变化
    python tools/tool2_因子相关性.py --factors 贴水率,波动率 --start 2022-01-01 --end 2025-12-31
"""

import argparse
import os
import sys

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import pandas as pd
import numpy as np

from core.data_center import load_reits_data
from core.factor_engine import load_factors_from_library, compute_factors
import config


def print_correlation_heatmap(corr_matrix, col_names):
    """打印文本形式的相关性热力图。"""
    n = len(col_names)

    # 列头
    header = f"{'':>14}" + "".join(f"{n:>8}" for n in col_names)
    print(header)
    print("-" * len(header))

    for i, name in enumerate(col_names):
        row = f"{name:>14}"
        for j in range(n):
            val = corr_matrix.iloc[i, j]
            bar = "█" * int(abs(val) * 20)
            sign = "+" if val > 0 else "-" if val < 0 else " "
            row += f"{sign}{abs(val):.2f} "
        print(row)

    print("\n  图例: 正值=正相关, 负值=负相关, █ 每格≈0.05")


def main():
    parser = argparse.ArgumentParser(
        description='REITs 因子相关性分析工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        '--factors', type=str, default=None,
        help='要分析的因子列表, 逗号分隔 (默认: 所有可用因子). '
             '例如: --factors 贴水率,波动率,动量'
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

    start_date = args.start or config.start_date
    end_date = args.end or config.end_date

    # 解析因子列表
    if args.factors:
        target_factors = [f.strip() for f in args.factors.split(',')]
    else:
        target_factors = None  # 全部

    print("=" * 60)
    print("       REITs 因子相关性分析")
    print("=" * 60)
    print(f"  时间范围:   {start_date} ~ {end_date}")

    # ----------------------------------------------------------------
    # Step 1: 加载数据
    # ----------------------------------------------------------------
    print("\n[1/3] 加载 REITs 行情数据...")
    df = load_reits_data(config.data_dir, start_date, end_date)
    print(f"      数据加载完成: {df['ts_code'].nunique()} 只 REITs, {len(df)} 行")

    # ----------------------------------------------------------------
    # Step 2: 加载并计算因子
    # ----------------------------------------------------------------
    print(f"[2/3] 加载因子库...")
    all_factor_modules = load_factors_from_library(config.factor_dir)

    # 筛选目标因子
    if target_factors:
        factor_modules = {}
        for f in target_factors:
            if f in all_factor_modules:
                factor_modules[f] = all_factor_modules[f]
            else:
                print(f"  [警告] 因子 '{f}' 不在因子库中, 跳过")
        if not factor_modules:
            print("  [错误] 没有有效的因子!")
            sys.exit(1)
    else:
        factor_modules = all_factor_modules

    factor_names = list(factor_modules.keys())
    print(f"      分析因子 ({len(factor_names)}): {factor_names}")

    print("      计算因子值...")
    df = compute_factors(df, factor_modules)

    # 收集因子列名
    factor_cols = []
    for fname in factor_names:
        # 匹配所有以 fname 开头的列
        matched = [c for c in df.columns if c == fname or c.startswith(fname + '_')]
        factor_cols.extend(matched)

    if not factor_cols:
        print("  [错误] 没有找到有效的因子列!")
        print(f"  现有列: {list(df.columns)}")
        sys.exit(1)

    # 去重
    factor_cols = list(dict.fromkeys(factor_cols))
    print(f"      因子列: {factor_cols}")

    # ----------------------------------------------------------------
    # Step 3: 计算相关矩阵
    # ----------------------------------------------------------------
    print(f"[3/3] 计算 Spearman 相关系数矩阵...")
    df_valid = df[factor_cols].dropna()

    if len(df_valid) < 10:
        print(f"  [错误] 有效数据不足 ({len(df_valid)} 行), 无法计算相关性!")
        sys.exit(1)

    corr_matrix = df_valid.corr(method='spearman')

    # 输出
    print("\n" + "=" * 60)
    print("          Spearman 秩相关系数矩阵")
    print("=" * 60)
    print_correlation_heatmap(corr_matrix, factor_cols)

    # 保存 CSV
    os.makedirs(config.analysis_dir, exist_ok=True)
    output_path = os.path.join(config.analysis_dir, '因子相关性矩阵.csv')
    corr_matrix.to_csv(output_path, encoding='utf-8-sig')
    print(f"\n  相关性矩阵已保存至: {output_path}")

    # 额外: 找出高相关的因子对 (|corr| > 0.7)
    high_corr_pairs = []
    for i in range(len(factor_cols)):
        for j in range(i + 1, len(factor_cols)):
            val = corr_matrix.iloc[i, j]
            if abs(val) > 0.7:
                high_corr_pairs.append((factor_cols[i], factor_cols[j], round(val, 3)))

    if high_corr_pairs:
        print("\n  [高相关警告] 以下因子对具有强相关 (|r| > 0.7):")
        for f1, f2, r in high_corr_pairs:
            print(f"    {f1} <-> {f2}: r = {r:.3f}")
    else:
        print("\n  [通过] 未发现强线性相关的因子对 (|r| > 0.7)。")


if __name__ == '__main__':
    main()
