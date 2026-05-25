"""
REITs 数据中心
从81个独立CSV加载并合并为统一DataFrame
"""
import os
import glob
import pandas as pd
import numpy as np


# 原始CSV列名 → 统一列名 映射
COLUMN_MAP = {
    "代码": "ts_code",
    "简称": "name",
    "时间": "trade_date",
    "开盘价(元)": "open",
    "收盘价(元)": "close",
    "最高价(元)": "high",
    "最低价(元)": "low",
    "前收盘价(元)": "pre_close",
    "涨跌幅(%)": "pct_chg",
    "成交量(股)": "vol",
    "成交金额(元)": "amount",
    "换手率(%)": "turnover_rate",
    "贴水率(%)": "discount_rate",
    "振幅(元)": "amplitude",
}

# 需要的输出列（按顺序）
OUTPUT_COLUMNS = [
    "ts_code", "name", "trade_date", "open", "high", "low", "close",
    "pre_close", "pct_chg", "vol", "amount", "turnover_rate",
    "discount_rate", "amplitude",
]


def _read_single_csv(filepath: str) -> pd.DataFrame:
    """读取单个REITs CSV文件并标准化列名"""
    df = pd.read_csv(filepath, encoding="gbk")
    # 重命名列
    df = df.rename(columns=COLUMN_MAP)
    # 只保留需要的列
    available_cols = [c for c in OUTPUT_COLUMNS if c in df.columns]
    df = df[available_cols]
    # 处理成交量、成交金额中的逗号（如 "24,724,550.0000"）
    for col in ["vol", "amount"]:
        if col in df.columns and df[col].dtype == object:
            df[col] = df[col].str.replace(",", "", regex=False)
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def load_reits_data(
    data_dir: str,
    start_date: str = None,
    end_date: str = None,
) -> pd.DataFrame:
    """
    从81个独立CSV加载并合并为统一DataFrame

    CSV路径: {data_dir}/逐股输出(REITs)/逐股输出（REITs）_{code}.csv
    编码: gbk

    参数
    ----
    data_dir : str
        REITs数据根目录（包含 逐股输出(REITs)/ 子目录）
    start_date : str, optional
        起始日期，格式 'YYYY-MM-DD'
    end_date : str, optional
        结束日期，格式 'YYYY-MM-DD'

    返回
    ----
    pd.DataFrame
        包含列: ts_code, name, trade_date, open, high, low, close,
        pre_close, pct_chg, vol, amount, turnover_rate, discount_rate, amplitude
    """
    csv_dir = os.path.join(data_dir, "逐股输出(REITs)")
    if not os.path.isdir(csv_dir):
        raise FileNotFoundError(f"数据目录不存在: {csv_dir}")

    pattern = os.path.join(csv_dir, "逐股输出（REITs）_*.csv")
    csv_files = glob.glob(pattern)

    if not csv_files:
        raise FileNotFoundError(f"未找到REITs CSV文件，搜索路径: {pattern}")

    dfs = []
    for fp in sorted(csv_files):
        try:
            df_single = _read_single_csv(fp)
            dfs.append(df_single)
        except Exception as e:
            print(f"警告: 读取 {fp} 失败: {e}")

    if not dfs:
        raise ValueError("未能成功读取任何REITs CSV文件")

    df_all = pd.concat(dfs, ignore_index=True)

    # 转换 trade_date 为 datetime
    df_all["trade_date"] = pd.to_datetime(df_all["trade_date"], errors="coerce")

    # 过滤日期范围
    if start_date is not None:
        df_all = df_all[df_all["trade_date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        df_all = df_all[df_all["trade_date"] <= pd.Timestamp(end_date)]

    # 排序
    df_all = df_all.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)

    # 确保数值列类型正确
    numeric_cols = [
        "open", "high", "low", "close", "pre_close", "pct_chg",
        "vol", "amount", "turnover_rate", "discount_rate", "amplitude",
    ]
    for col in numeric_cols:
        if col in df_all.columns:
            df_all[col] = pd.to_numeric(df_all[col], errors="coerce")

    return df_all


def load_index_data(
    data_dir: str,
    index_codes: dict,
    start_date: str = None,
    end_date: str = None,
) -> dict:
    """
    加载指数数据，返回 {显示名称: pd.Series(index=date, values=close)}

    参数
    ----
    data_dir : str
        REITs数据根目录
    index_codes : dict
        {显示名称: ('code', '简称')}，如 {'沪深300': ('000300.SH', '沪深300')}
    start_date, end_date : str, optional
        日期过滤

    返回
    ----
    dict
        {显示名称: pd.Series}，归一化到起始日=1
    """
    csv_dir = os.path.join(data_dir, "逐股输出(指数)")
    if not os.path.isdir(csv_dir):
        print(f"警告: 指数数据目录不存在: {csv_dir}")
        return {}

    result = {}
    for display_name, (code, _) in index_codes.items():
        fname = f"逐股输出（指数）_{code}.csv"
        filepath = os.path.join(csv_dir, fname)
        if not os.path.isfile(filepath):
            print(f"警告: 指数文件不存在: {filepath}")
            continue

        try:
            df = pd.read_csv(filepath, encoding="gbk")
            df = df.rename(columns={"时间": "trade_date", "收盘价(元)": "close"})
            df["trade_date"] = pd.to_datetime(df["trade_date"], errors="coerce")
            # 处理千分位逗号（如 "1,316.4550"）
            if df["close"].dtype == object:
                df["close"] = df["close"].str.replace(",", "", regex=False)
            df["close"] = pd.to_numeric(df["close"], errors="coerce")
            df = df[["trade_date", "close"]].dropna()
            df = df.sort_values("trade_date")

            # 日期过滤
            if start_date:
                df = df[df["trade_date"] >= pd.Timestamp(start_date)]
            if end_date:
                df = df[df["trade_date"] <= pd.Timestamp(end_date)]

            if df.empty:
                print(f"警告: {display_name} 在指定日期范围内无数据")
                continue

            # 归一化到起始日=1
            close_series = df.set_index("trade_date")["close"]
            close_series = close_series / close_series.iloc[0]
            result[display_name] = close_series

        except Exception as e:
            print(f"警告: 加载指数 {display_name} 失败: {e}")

    return result
