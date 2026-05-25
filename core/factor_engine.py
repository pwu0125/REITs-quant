"""
REITs 因子引擎
因子加载、计算、排名
"""
import os
import sys
import importlib.util
import pandas as pd
import numpy as np


def load_factors_from_library(factor_dir: str) -> dict:
    """
    从因子库目录加载所有因子模块

    参数
    ----
    factor_dir : str
        因子库目录路径，包含若干 .py 因子文件

    返回
    ----
    dict
        {因子名: module} 映射。
        因子名从模块的 FA_INTRO['选股因子案例'][0] 提取，
        若无法提取则使用文件名（不含扩展名）。
    """
    factors = {}
    if not os.path.isdir(factor_dir):
        print(f"警告: 因子库目录不存在: {factor_dir}")
        return factors

    # 确保 factor_dir 在 sys.path 中
    if factor_dir not in sys.path:
        sys.path.insert(0, factor_dir)

    for fname in sorted(os.listdir(factor_dir)):
        if fname.startswith("_") or not fname.endswith(".py"):
            continue

        module_name = fname[:-3]  # 去掉 .py
        filepath = os.path.join(factor_dir, fname)

        try:
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        except Exception as e:
            print(f"警告: 加载因子模块 {fname} 失败: {e}")
            continue

        # 检查是否有 add_factor 函数
        if not hasattr(mod, "add_factor"):
            print(f"警告: 因子模块 {fname} 缺少 add_factor 函数，跳过")
            continue

        # 提取因子名: 使用文件名（中文），同时注册 FA_INTRO 中的英文名作为别名
        factor_name = module_name  # 中文名（文件名stem），作为主键
        if hasattr(mod, "FA_INTRO") and isinstance(mod.FA_INTRO, dict):
            intro = mod.FA_INTRO
            if "选股因子案例" in intro:
                case = intro["选股因子案例"]
                if isinstance(case, (list, tuple)) and len(case) > 0:
                    alias = str(case[0])
                    if alias != module_name:
                        factors[alias] = mod  # 注册英文别名

        factors[factor_name] = mod

    return factors


def compute_factors(
    df: pd.DataFrame,
    factor_list: list,
    factor_modules: dict,
) -> pd.DataFrame:
    """
    计算因子并添加到df

    参数
    ----
    df : pd.DataFrame
        行情数据，必须包含 ts_code, trade_date 及所有行情字段
    factor_list : list of tuple
        格式: [('因子名', ascending_bool, param, weight), ...]
        - 因子名: str, 对应 factor_modules 中的 key
        - ascending_bool: bool, True=升序排名（值越小越好）
        - param: str, 传递给 add_factor 的 param 参数（可为空字符串）
        - weight: float, 因子权重
    factor_modules : dict
        {因子名: module} 映射，由 load_factors_from_library 返回

    返回
    ----
    pd.DataFrame
        原 df 加上各因子列。
        因子列名格式: '{因子名}_{param}'（若param为空则直接使用因子名）
    """
    df = df.copy()

    for factor_name, ascending, param, weight in factor_list:
        mod = factor_modules.get(factor_name)
        if mod is None:
            print(f"警告: 因子 '{factor_name}' 未在因子库中找到，跳过")
            continue

        # 自动转换参数类型：数字字符串 → int/float
        if isinstance(param, str) and param:
            try:
                param = int(param) if '.' not in param else float(param)
            except (ValueError, TypeError):
                pass  # 保持原字符串

        # 构建列名
        param_str = str(param) if param else ""
        if param_str:
            col_name = f"{factor_name}_{param_str}"
        else:
            col_name = factor_name

        # 对每只股票独立计算因子
        result_parts = []
        for code, group in df.groupby("ts_code"):
            # 保存原始索引以便后续对齐
            orig_idx = group.index
            group_sorted = group.sort_values("trade_date").reset_index(drop=True)
            try:
                factor_result = mod.add_factor(group_sorted, param=param, col_name=col_name)
                # factor_result 应该包含 index 和因子列
                if isinstance(factor_result, pd.DataFrame) and col_name in factor_result.columns:
                    # 将因子值映射回原始 df 的索引
                    factor_vals = factor_result[col_name].values
                    result_parts.append(pd.DataFrame(
                        {col_name: factor_vals},
                        index=orig_idx
                    ))
                else:
                    result_parts.append(pd.DataFrame(
                        {col_name: np.nan},
                        index=orig_idx
                    ))
            except Exception as e:
                print(f"警告: 计算因子 {col_name} 于 {code} 失败: {e}")
                result_parts.append(pd.DataFrame(
                    {col_name: np.nan},
                    index=orig_idx
                ))

        if result_parts:
            factor_series = pd.concat(result_parts)
            df[col_name] = factor_series[col_name]
        else:
            df[col_name] = np.nan

    return df


def rank_stocks(
    df: pd.DataFrame,
    factor_list: list,
    filter_list: list,
    date: str,
) -> pd.Series:
    """
    在某一天对全市场REITs排名

    参数
    ----
    df : pd.DataFrame
        包含因子列的行情数据
    factor_list : list of tuple
        格式: [('因子名', ascending_bool, param, weight), ...]
    filter_list : list of tuple
        前置过滤条件，格式: [('因子名', 'param', 'rank:<=N', True), ...]
        最后一个元素 True/False 表示是否启用该过滤条件
    date : str
        排名日期，格式 'YYYY-MM-DD'

    返回
    ----
    pd.Series
        index=ts_code, values=综合得分（越低越好），已按得分升序排列
    """
    target_date = pd.Timestamp(date)
    day_data = df[df["trade_date"] == target_date].copy()

    if day_data.empty:
        return pd.Series(dtype=float)

    day_data = day_data.set_index("ts_code")

    # ---- 前置过滤 ----
    for filter_item in filter_list:
        if len(filter_item) < 4:
            continue
        f_name, f_param, f_rule, f_enabled = filter_item[:4]
        if not f_enabled:
            continue

        # 构建过滤列名
        param_str = str(f_param) if f_param else ""
        col = f"{f_name}_{param_str}" if param_str else f_name

        if col not in day_data.columns:
            continue

        # 解析规则: 'rank:<=N' 或 'rank:>=N' 或 直接数值过滤
        rule = str(f_rule).strip()
        if rule.startswith("rank:"):
            # 基于排名的过滤
            rank_part = rule[5:]  # 去掉 'rank:'
            # 解析方向: <=N 或 >=N
            if "<=" in rank_part:
                n_val = float(rank_part.replace("<=", "").strip())
                ranks = day_data[col].rank(ascending=True, na_option="bottom")
                keep_mask = ranks <= n_val
            elif ">=" in rank_part:
                n_val = float(rank_part.replace(">=", "").strip())
                ranks = day_data[col].rank(ascending=False, na_option="bottom")
                keep_mask = ranks <= n_val
            else:
                # 默认: <=N
                n_val = float(rank_part)
                ranks = day_data[col].rank(ascending=True, na_option="bottom")
                keep_mask = ranks <= n_val
            day_data = day_data[keep_mask]
        else:
            # 尝试数值过滤
            try:
                day_data = day_data.query(f"{col} {rule}")
            except Exception:
                pass

    if day_data.empty:
        return pd.Series(dtype=float)

    # ---- 加权排名求和 ----
    scores = pd.Series(0.0, index=day_data.index)

    for factor_name, ascending, param, weight in factor_list:
        param_str = str(param) if param else ""
        col = f"{factor_name}_{param_str}" if param_str else factor_name

        if col not in day_data.columns:
            continue

        # 排名: 得分越低越好（rank 越小 = 越好）
        if ascending:
            # 升序排名: 值越小 → rank越小 → 得分越小
            rank_series = day_data[col].rank(ascending=True, na_option="bottom")
        else:
            # 降序排名: 值越大 → rank越小 → 得分越小
            rank_series = day_data[col].rank(ascending=False, na_option="bottom")

        scores += rank_series * weight

    # 按得分升序（得分越低越好）
    scores = scores.sort_values(ascending=True)

    return scores
