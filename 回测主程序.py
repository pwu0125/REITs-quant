# -*- coding: utf-8 -*-
"""
REITs 量化回测主程序
====================
4步流水线: 数据加载 → 因子计算 → 选股 → 回测模拟

用法:
    python 回测主程序.py
"""

import pandas as pd
import numpy as np
import sys
import os

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.data_center import load_reits_data
from core.factor_engine import load_factors_from_library, compute_factors
from core.backtest_engine import run_backtest
import config


def main():
    print("=" * 60)
    print("       REITs 量化回测框架 v1.0")
    print("=" * 60)

    # ================================================================
    # Step 1: 加载 REITs 行情数据
    # ================================================================
    if config.running_mode and 1 in config.running_mode:
        print("\n[Step 1] 加载 REITs 行情数据...")
        print(f"  数据目录: {config.data_dir}")
        print(f"  时间范围: {config.start_date} ~ {config.end_date}")

        df = load_reits_data(config.data_dir, config.start_date, config.end_date)
        n_reits = df['ts_code'].nunique() if 'ts_code' in df.columns else len(df)
        print(f"  加载完成: {n_reits} 只 REITs, {len(df)} 行数据")
    else:
        print("\n[Step 1] 跳过 (running_mode 不含 1)")
        df = None

    # ================================================================
    # Step 2: 加载因子库，计算因子
    # ================================================================
    if config.running_mode and 2 in config.running_mode:
        print("\n[Step 2] 加载因子库...")
        print(f"  因子库路径: {config.factor_dir}")

        factor_modules = load_factors_from_library(config.factor_dir)
        factor_names = list(factor_modules.keys())
        print(f"  已加载 {len(factor_names)} 个因子: {factor_names}")

        if df is not None:
            print("  正在计算因子值...")
            df = compute_factors(df, factor_modules)
            print(f"  因子计算完成, 数据维度: {df.shape}")
    else:
        print("\n[Step 2] 跳过 (running_mode 不含 2)")
        factor_names = []

    # ================================================================
    # Step 3-4: 选股 + 回测模拟
    # ================================================================
    if config.running_mode and (3 in config.running_mode or 4 in config.running_mode):
        print(f"\n[Step 3-4] 运行回测 ({len(config.strategy_list)} 个策略)...")

        results = run_backtest(config)

        # ----- 输出结果 -----
        print("\n" + "=" * 60)
        print("             回 测 结 果 汇 总")
        print("=" * 60)

        metrics_dict = results.get('metrics', {})
        for strategy_name, metrics in metrics_dict.items():
            print(f"\n{'─' * 50}")
            print(f"  【{strategy_name}】")
            print(f"{'─' * 50}")
            print(f"    总收益:    {metrics.get('total_return', 0):>10.2%}")
            print(f"    年化收益:  {metrics.get('annual_return', 0):>10.2%}")
            print(f"    夏普比率:  {metrics.get('sharpe', 0):>10.2f}")
            print(f"    最大回撤:  {metrics.get('max_drawdown', 0):>10.2%}")
            print(f"    Calmar:    {metrics.get('calmar', 0):>10.2f}")
            if 'annual_volatility' in metrics:
                print(f"    年化波动:  {metrics['annual_volatility']:>10.2%}")
            if 'win_rate' in metrics:
                print(f"    胜率:      {metrics['win_rate']:>10.2%}")

        # ----- 保存详细结果 -----
        os.makedirs(config.output_dir, exist_ok=True)
        summary_path = os.path.join(config.output_dir, '回测汇总.csv')
        pd.DataFrame(metrics_dict).T.to_csv(summary_path, encoding='utf-8-sig')
        print(f"\n  详细结果已保存至: {summary_path}")
    else:
        print("\n[Step 3-4] 跳过 (running_mode 不含 3 或 4)")

    print("\n" + "=" * 60)
    print("       回测完成!")
    print("=" * 60)


if __name__ == '__main__':
    main()
