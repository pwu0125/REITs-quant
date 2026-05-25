"""
REITs 回测引擎
完整回测流水线: 加载数据 → 计算因子 → 选股 → 模拟交易
"""
import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from .data_center import load_reits_data, load_index_data
from .factor_engine import load_factors_from_library, compute_factors, rank_stocks
from .evaluate import calculate_metrics

warnings.filterwarnings("ignore")


def _get_rebalance_dates(
    dates: pd.DatetimeIndex,
    hold_period: str,
) -> pd.DatetimeIndex:
    """
    根据换仓周期确定换仓日

    参数
    ----
    dates : pd.DatetimeIndex
        所有交易日
    hold_period : str
        'D' = 每日, 'W' = 每周最后一个交易日, 'M' = 每月最后一个交易日

    返回
    ----
    pd.DatetimeIndex
        换仓日列表
    """
    if hold_period.upper() == "D":
        return dates

    dates = dates.sort_values()
    df_dates = pd.DataFrame({"date": dates})

    if hold_period.upper() == "W":
        # 每周最后一个交易日
        # 使用 strftime 避免 isocalendar() 索引对齐问题
        df_dates["year_week"] = dates.strftime("%G-W%V")
        rebalance = df_dates.groupby("year_week")["date"].max().values

    elif hold_period.upper() == "M":
        # 每月最后一个交易日
        df_dates["year_month"] = dates.strftime("%Y-%m")
        rebalance = df_dates.groupby("year_month")["date"].max().values

    else:
        raise ValueError(f"不支持的hold_period: {hold_period}，请使用 'D', 'W', 或 'M'")

    return pd.DatetimeIndex(sorted(rebalance))


def _process_single_strategy(
    df: pd.DataFrame,
    strategy: dict,
    factor_modules: dict,
    initial_cash: float,
    commission: float,
    all_dates: pd.DatetimeIndex,
    rebalance_dates: set,
) -> dict:
    """
    处理单个策略的回测

    返回
    ----
    dict
        包含 'equity_curve', 'metrics', 'trades' 三个 key
    """
    strategy_name = strategy.get("name", "unnamed")
    select_num = strategy.get("select_num", 10)
    factor_list = strategy.get("factor_list", [])
    filter_list = strategy.get("filter_list", [])

    # 获取所有 ts_code
    all_codes = df["ts_code"].unique()

    # 状态变量
    cash = initial_cash
    holdings: Dict[str, float] = {}  # {ts_code: shares}
    nav_history: List[dict] = []
    trades: List[dict] = []

    # 获取每日的 close 快照
    close_pivot = df.pivot_table(
        index="trade_date", columns="ts_code", values="close", aggfunc="last"
    )

    for i, date in enumerate(all_dates):
        if date not in close_pivot.index:
            continue

        close_prices = close_pivot.loc[date]

        # ---- 计算当日净值 ----
        holding_value = 0.0
        for code, shares in holdings.items():
            price = close_prices.get(code, np.nan)
            if not np.isnan(price) and price > 0:
                holding_value += shares * price

        nav = cash + holding_value

        # ---- 换仓日操作 ----
        if date in rebalance_dates:
            # 1) 卖出所有持仓（按当日 close）
            sell_proceeds = 0.0
            sold_codes = []
            for code, shares in list(holdings.items()):
                price = close_prices.get(code, np.nan)
                if not np.isnan(price) and price > 0:
                    proceeds = shares * price * (1 - commission)
                    sell_proceeds += proceeds
                    sold_codes.append(code)
                    trades.append({
                        "date": date,
                        "strategy": strategy_name,
                        "ts_code": code,
                        "action": "sell",
                        "price": price,
                        "shares": shares,
                        "amount": shares * price,
                        "commission": shares * price * commission,
                    })
            cash += sell_proceeds
            for code in sold_codes:
                del holdings[code]

            # 2) 选股
            date_str = date.strftime("%Y-%m-%d")
            ranked = rank_stocks(df, factor_list, filter_list, date_str)

            selected_codes = list(ranked.index[:select_num]) if len(ranked) > 0 else []
            selected_codes = [c for c in selected_codes if c in close_prices.index]

            # 3) 等权买入
            if len(selected_codes) > 0:
                cash_per_stock = cash / len(selected_codes)
                for code in selected_codes:
                    price = close_prices.get(code, np.nan)
                    if np.isnan(price) or price <= 0:
                        continue
                    # 买入成本 = 股价 * (1 + commission)
                    cost_per_share = price * (1 + commission)
                    shares_to_buy = cash_per_stock / cost_per_share
                    actual_cost = shares_to_buy * cost_per_share
                    cash -= actual_cost
                    holdings[code] = holdings.get(code, 0) + shares_to_buy
                    trades.append({
                        "date": date,
                        "strategy": strategy_name,
                        "ts_code": code,
                        "action": "buy",
                        "price": price,
                        "shares": shares_to_buy,
                        "amount": shares_to_buy * price,
                        "commission": shares_to_buy * price * commission,
                    })

        # 记录当日净值
        # 重新计算（买入后更新 cash + holdings）
        final_holding_value = 0.0
        for code, shares in holdings.items():
            price = close_prices.get(code, np.nan)
            if not np.isnan(price) and price > 0:
                final_holding_value += shares * price

        nav_history.append({
            "date": date,
            "nav": cash + final_holding_value,
            "strategy": strategy_name,
        })

    # ---- 汇总结果 ----
    equity_df = pd.DataFrame(nav_history)
    if equity_df.empty:
        return {
            "equity_curve": {"dates": [], "nav": []},
            "metrics": {},
            "trades": [],
        }

    nav_series = equity_df.set_index("date")["nav"]
    metrics = calculate_metrics(nav_series)

    return {
        "equity_curve": {
            "dates": [d.strftime("%Y-%m-%d") for d in equity_df["date"].tolist()],
            "nav": equity_df["nav"].tolist(),
        },
        "metrics": metrics,
        "trades": trades,
    }


def run_backtest(config: Any) -> dict:
    """
    完整回测流水线: 加载数据 → 计算因子 → 选股 → 模拟交易

    参数
    ----
    config : dict 或 module
        包含以下字段的配置对象:
        - data_dir: str, REITs数据目录
        - factor_dir: str, 因子库目录
        - start_date: str, 起始日期
        - end_date: str, 结束日期
        - initial_cash: float, 初始资金（默认 1,000,000）
        - commission: float, 手续费率（默认 0.0003，万三）
        - strategy_list: list of dict
            每个 dict 包含:
            - name: str, 策略名称
            - hold_period: str, 'D'/'W'/'M'
            - select_num: int, 选股数量
            - factor_list: [('因子名', ascending, param, weight), ...]
            - filter_list: [('因子名', 'param', 'rule', enabled), ...]

    返回
    ----
    dict
        {
            'equity_curves': {策略名: {'dates': [...], 'nav': [...]}},
            'metrics': {策略名: {...}},
            'trades': {策略名: [...]}
        }
    """
    # ---- 解析配置 ----
    if isinstance(config, dict):
        cfg = config
    else:
        cfg = {k: v for k, v in vars(config).items() if not k.startswith("_")}

    data_dir = cfg.get("data_dir")
    factor_dir = cfg.get("factor_dir")
    start_date = cfg.get("start_date")
    end_date = cfg.get("end_date")
    initial_cash = cfg.get("initial_cash", 1_000_000)
    commission = cfg.get("commission", 0.0003)
    strategy_list = cfg.get("strategy_list", [])

    if data_dir is None:
        raise ValueError("config 中缺少 data_dir")
    if factor_dir is None:
        raise ValueError("config 中缺少 factor_dir")
    if not strategy_list:
        raise ValueError("config 中 strategy_list 为空")

    # ---- Step 1: 加载数据 ----
    print(f"[回测] 加载REITs数据: {data_dir}")
    df = load_reits_data(data_dir, start_date, end_date)
    print(f"[回测] 数据加载完成，共 {len(df)} 行，{df['ts_code'].nunique()} 只REITs")

    # ---- Step 1.5: 加载基准指数 ----
    benchmark_indices = cfg.get("benchmark_indices", {})
    benchmark_curves = {}
    if benchmark_indices:
        print(f"[回测] 加载基准指数: {list(benchmark_indices.keys())}")
        benchmark_curves = load_index_data(data_dir, benchmark_indices, start_date, end_date)
        for name, series in benchmark_curves.items():
            print(f"  {name}: {len(series)} 个交易日, 起始值={series.iloc[0]:.2f}, 终值={series.iloc[-1]:.2f}")

    # ---- Step 2: 加载因子模块 ----
    print(f"[回测] 加载因子库: {factor_dir}")
    factor_modules = load_factors_from_library(factor_dir)
    print(f"[回测] 已加载 {len(factor_modules)} 个因子: {list(factor_modules.keys())}")

    # ---- Step 3: 计算因子（预计算所有策略需要的因子） ----
    # 收集所有策略需要的因子（去重）
    all_factor_specs = {}
    for stg in strategy_list:
        for item in stg.get("factor_list", []):
            key = (item[0], item[2])  # (factor_name, param)
            if key not in all_factor_specs:
                all_factor_specs[key] = item

    all_factors_list = list(all_factor_specs.values())
    if all_factors_list:
        print(f"[回测] 预计算 {len(all_factors_list)} 个因子...")
        df = compute_factors(df, all_factors_list, factor_modules)
        print(f"[回测] 因子计算完成，共 {len(df.columns)} 列")
    else:
        print(f"[回测] 无需计算因子")

    # ---- Step 4: 模拟交易 ----
    all_dates = pd.DatetimeIndex(sorted(df["trade_date"].unique()))

    equity_curves = {}
    metrics = {}
    all_trades = {}

    for stg in strategy_list:
        name = stg.get("name", "unnamed")
        hold_period = stg.get("hold_period", "M")
        print(f"[回测] 运行策略: {name} (换仓周期={hold_period}, 选股数={stg.get('select_num', 10)})")

        rebalance_dates = _get_rebalance_dates(all_dates, hold_period)
        rebalance_set = set(rebalance_dates)

        result = _process_single_strategy(
            df=df,
            strategy=stg,
            factor_modules=factor_modules,
            initial_cash=initial_cash,
            commission=commission,
            all_dates=all_dates,
            rebalance_dates=rebalance_set,
        )

        equity_curves[name] = result["equity_curve"]
        metrics[name] = result["metrics"]
        all_trades[name] = result["trades"]

        print(f"  -> 总收益率: {result['metrics'].get('total_return', 0):.2%}, "
              f"夏普: {result['metrics'].get('sharpe', 0):.2f}, "
              f"最大回撤: {result['metrics'].get('max_drawdown', 0):.2%}")

    # ---- 添加基准指数曲线 ----
    for bm_name, bm_series in benchmark_curves.items():
        # 过滤到回测日期范围
        bm_dates = [d for d in all_dates if d in bm_series.index]
        if not bm_dates:
            continue
        bm_nav = bm_series[bm_dates].values
        equity_curves[bm_name] = {
            "dates": [d.strftime("%Y-%m-%d") for d in bm_dates],
            "nav": (bm_nav * initial_cash).tolist(),
        }
        # 计算基准指标
        nav_series = pd.Series(bm_nav, index=bm_dates) * initial_cash
        metrics[bm_name] = calculate_metrics(nav_series)
        print(f"  [基准] {bm_name}: 总收益={metrics[bm_name]['total_return']:.2%}, "
              f"夏普={metrics[bm_name]['sharpe']:.2f}, 最大回撤={metrics[bm_name]['max_drawdown']:.2%}")

    results = {
        "equity_curves": equity_curves,
        "metrics": metrics,
        "trades": all_trades,
    }

    # ---- 保存结果到文件 ----
    output_dir = cfg.get("output_dir")
    if output_dir:
        _save_results(equity_curves, metrics, all_trades, output_dir)

        # ---- 生成 HTML 报告 ----
        try:
            from .report import generate_report
            report_path = generate_report(
                equity_curves, metrics, all_trades,
                strategy_list, cfg, output_dir
            )
        except Exception as e:
            print(f"[回测] 报告生成失败: {e}")

    return results


def _save_results(equity_curves, metrics, trades, output_dir):
    """将回测结果保存到磁盘"""
    import os
    from datetime import datetime

    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 保存资金曲线
    curves_data = []
    for strategy, curve in equity_curves.items():
        for d, n in zip(curve["dates"], curve["nav"]):
            curves_data.append({"策略": strategy, "日期": d, "净值": n})
    curves_df = pd.DataFrame(curves_data)
    curves_path = os.path.join(output_dir, f"资金曲线_{timestamp}.csv")
    curves_df.to_csv(curves_path, index=False, encoding="utf-8-sig")
    print(f"[回测] 资金曲线已保存: {curves_path}")

    # 保存评价指标
    metrics_df = pd.DataFrame(metrics).T
    metrics_df.index.name = "策略"
    metrics_path = os.path.join(output_dir, f"绩效指标_{timestamp}.csv")
    metrics_df.to_csv(metrics_path, encoding="utf-8-sig")
    print(f"[回测] 绩效指标已保存: {metrics_path}")

    # 保存交易记录（取第一个策略的trades示例，文件太多则分别保存）
    for strategy, trade_list in trades.items():
        if not trade_list:
            continue
        trade_df = pd.DataFrame(trade_list)
        trade_path = os.path.join(output_dir, f"交易记录_{strategy}_{timestamp}.csv")
        trade_df.to_csv(trade_path, index=False, encoding="utf-8-sig")
    print(f"[回测] 交易记录已保存，共 {len(trades)} 个策略")
