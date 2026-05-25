# -*- coding: utf-8 -*-
"""
多策略对比分析工具
==================
运行 config 中定义的所有策略，生成对比表和资金曲线图。

用法:
    python tools/tool3_策略对比.py
    python tools/tool3_策略对比.py --strategies 纯贴水率,贴水率_低波
    python tools/tool3_策略对比.py --no-plot  # 仅输出对比表，不画图
"""

import argparse
import os
import sys

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import pandas as pd
import numpy as np

from core.backtest_engine import run_backtest
import config


def plot_equity_curves(results, output_path):
    """
    绘制多策略资金曲线对比图。

    参数
    ----
    results: dict, run_backtest 返回的结果字典
    output_path: str, 图片保存路径
    """
    try:
        import matplotlib
        matplotlib.use('Agg')  # 无 GUI 后端
        import matplotlib.pyplot as plt
        import matplotlib.ticker as mticker
    except ImportError:
        print("  [警告] matplotlib 未安装, 跳过绘图。")
        print("         安装: pip install matplotlib")
        return

    equity_dict = results.get('equity_curves', {})
    if not equity_dict:
        print("  [警告] 回测结果中无资金曲线数据, 跳过绘图。")
        return

    # 设置中文字体（macOS）
    plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'SimHei', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    fig, axes = plt.subplots(2, 1, figsize=(14, 10), gridspec_kw={'height_ratios': [3, 1]})

    # ----- 上图: 资金曲线 -----
    ax1 = axes[0]
    colors = plt.cm.tab10(np.linspace(0, 1, max(len(equity_dict), 1)))

    for idx, (name, equity_series) in enumerate(equity_dict.items()):
        if isinstance(equity_series, pd.DataFrame):
            # 如果是 DataFrame, 取第一列或 'equity' 列
            if 'equity' in equity_series.columns:
                series = equity_series['equity']
            else:
                series = equity_series.iloc[:, 0]
        else:
            series = equity_series

        if not isinstance(series, pd.Series):
            continue

        color = colors[idx % len(colors)]
        ax1.plot(series.index, series.values, label=name, color=color, linewidth=1.2)

    ax1.axhline(y=config.initial_cash, color='gray', linestyle='--', alpha=0.5, label='初始资金')
    ax1.set_title('REITs 多策略资金曲线对比', fontsize=14, fontweight='bold')
    ax1.set_ylabel('资金 (元)')
    ax1.legend(loc='upper left', fontsize=9, framealpha=0.9)
    ax1.grid(True, alpha=0.3)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x/1e4:.0f}万'))

    # ----- 下图: 回撤曲线 -----
    ax2 = axes[1]
    for idx, (name, equity_series) in enumerate(equity_dict.items()):
        if isinstance(equity_series, pd.DataFrame):
            if 'equity' in equity_series.columns:
                series = equity_series['equity']
            else:
                series = equity_series.iloc[:, 0]
        else:
            series = equity_series

        if not isinstance(series, pd.Series):
            continue

        # 计算回撤
        cummax = series.expanding().max()
        drawdown = (series - cummax) / cummax

        color = colors[idx % len(colors)]
        ax2.fill_between(
            drawdown.index, 0, drawdown.values,
            label=name, color=color, alpha=0.3, linewidth=0.5
        )

    ax2.set_title('回撤曲线', fontsize=12)
    ax2.set_ylabel('回撤')
    ax2.set_xlabel('日期')
    ax2.grid(True, alpha=0.3)
    ax2.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"\n  资金曲线图已保存至: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='REITs 多策略对比分析工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        '--strategies', type=str, default=None,
        help='要对比的策略名称, 逗号分隔 (默认: config 中所有策略). '
             '例如: --strategies 纯贴水率,贴水率_低波'
    )
    parser.add_argument(
        '--no-plot', action='store_true',
        help='不绘制资金曲线图, 仅输出对比表'
    )
    args = parser.parse_args()

    # 筛选策略
    if args.strategies:
        target_names = set(s.strip() for s in args.strategies.split(','))
        selected_strategies = [s for s in config.strategy_list if s['name'] in target_names]
        if not selected_strategies:
            print(f"[错误] 未找到匹配的策略: {args.strategies}")
            print(f"可用策略: {[s['name'] for s in config.strategy_list]}")
            sys.exit(1)
    else:
        selected_strategies = config.strategy_list

    print("=" * 60)
    print("       REITs 多策略对比分析")
    print("=" * 60)
    print(f"  对比策略数: {len(selected_strategies)}")
    for s in selected_strategies:
        print(f"    - {s['name']} (调仓: {s['hold_period']}, 选股: {s['select_num']})")

    # 构建临时 config 来只跑选定的策略
    class TempConfig:
        pass

    temp_config = TempConfig()
    for attr in dir(config):
        if not attr.startswith('_'):
            setattr(temp_config, attr, getattr(config, attr))
    temp_config.strategy_list = selected_strategies

    # 运行回测
    print("\n" + "-" * 40)
    print("  运行回测中...")
    results = run_backtest(temp_config)

    # ----- 输出对比表 -----
    metrics_dict = results.get('metrics', {})
    if not metrics_dict:
        print("  [错误] 回测未返回结果!")
        sys.exit(1)

    # 构建 DataFrame
    metrics_rows = []
    metric_keys = ['total_return', 'annual_return', 'sharpe', 'max_drawdown', 'calmar']

    for name, m in metrics_dict.items():
        row = {'策略': name}
        row['总收益'] = m.get('total_return', np.nan)
        row['年化收益'] = m.get('annual_return', np.nan)
        row['夏普比率'] = m.get('sharpe', np.nan)
        row['最大回撤'] = m.get('max_drawdown', np.nan)
        row['Calmar'] = m.get('calmar', np.nan)
        if 'annual_volatility' in m:
            row['年化波动'] = m['annual_volatility']
        if 'win_rate' in m:
            row['胜率'] = m['win_rate']
        metrics_rows.append(row)

    df_compare = pd.DataFrame(metrics_rows).set_index('策略')

    # 格式化输出
    print("\n" + "=" * 72)
    print("                    策 略 对 比 表")
    print("=" * 72)

    # 表头
    col_widths = {'总收益': 10, '年化收益': 10, '夏普比率': 9, '最大回撤': 10, 'Calmar': 9}
    header = f"{'策略':<16}"
    for col in df_compare.columns:
        header += f"{col:>{col_widths.get(col, 10)}}"
    print(header)
    print("-" * len(header))

    for name, row in df_compare.iterrows():
        line = f"{name:<16}"
        line += f"{row['总收益']:>10.2%}" if not pd.isna(row['总收益']) else f"{'N/A':>10}"
        line += f"{row['年化收益']:>10.2%}" if not pd.isna(row['年化收益']) else f"{'N/A':>10}"
        line += f"{row['夏普比率']:>9.2f}" if not pd.isna(row['夏普比率']) else f"{'N/A':>9}"
        line += f"{row['最大回撤']:>10.2%}" if not pd.isna(row['最大回撤']) else f"{'N/A':>10}"
        line += f"{row['Calmar']:>9.2f}" if not pd.isna(row['Calmar']) else f"{'N/A':>9}"
        print(line)

    # 保存 CSV
    os.makedirs(config.analysis_dir, exist_ok=True)
    csv_path = os.path.join(config.analysis_dir, '策略对比表.csv')
    df_compare.to_csv(csv_path, encoding='utf-8-sig')
    print(f"\n  对比表已保存至: {csv_path}")

    # 绘图
    if not args.no_plot:
        plot_path = os.path.join(config.analysis_dir, '资金曲线对比.png')
        plot_equity_curves(results, plot_path)

    print("\n" + "=" * 60)
    print("       分析完成!")
    print("=" * 60)


if __name__ == '__main__':
    main()
