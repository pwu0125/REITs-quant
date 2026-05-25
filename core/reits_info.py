"""
REITs 基本信息数据库
- 从 Choice 数据 Excel 构建 SQLite 数据库
- 支持按名称、类型、城市、规模等维度查询和统计
- 自动从项目名称中提取城市（支持多城市）
- 标记是否有交易数据（回测81只 vs 全量123只）
"""
import os
import re
import sqlite3
import pandas as pd
from typing import Optional, List, Union


# ============================================================
# 城市提取 — 从项目名称中识别城市
# ============================================================

# 中国主要城市名称（含地级市）
CITY_PATTERNS = [
    # 直辖市
    '北京', '上海', '天津', '重庆',
    # 省会 + 计划单列市
    '广州', '深圳', '成都', '杭州', '武汉', '南京', '苏州', '西安',
    '长沙', '青岛', '郑州', '济南', '合肥', '福州', '厦门', '东莞',
    '佛山', '无锡', '宁波', '大连', '沈阳', '昆明', '南宁', '长春',
    '太原', '贵阳', '南昌', '哈尔滨', '兰州', '海口', '银川', '西宁',
    '呼和浩特', '拉萨', '乌鲁木齐',
    # 广东
    '珠海', '惠州', '中山', '江门', '汕头', '湛江', '肇庆', '清远',
    '茂名', '韶关', '揭阳', '梅州', '潮州', '河源', '汕尾', '阳江', '云浮',
    # 浙江
    '温州', '绍兴', '嘉兴', '金华', '台州', '湖州', '衢州', '丽水', '舟山',
    # 江苏
    '常州', '南通', '徐州', '扬州', '盐城', '泰州', '镇江', '淮安', '连云港',
    # 山东
    '烟台', '潍坊', '济宁', '临沂', '淄博', '菏泽', '德州', '威海', '东营',
    # 福建
    '泉州', '漳州', '龙岩', '三明', '莆田', '宁德', '南平',
    # 广西
    '桂林', '柳州', '北海', '玉林', '防城港',
    # 安徽
    '芜湖', '马鞍山', '安庆', '蚌埠', '阜阳', '滁州', '六安', '亳州',
    # 湖北
    '宜昌', '襄阳', '荆州', '十堰', '黄冈', '孝感', '荆门', '鄂州',
    # 湖南
    '株洲', '湘潭', '衡阳', '岳阳', '常德', '郴州', '邵阳', '益阳', '永州',
    # 河北
    '石家庄', '唐山', '保定', '邯郸', '廊坊', '沧州', '秦皇岛', '承德', '邢台', '张家口', '衡水',
    # 河南
    '洛阳', '开封', '新乡', '安阳', '许昌', '平顶山', '焦作', '南阳', '信阳', '商丘', '周口',
    # 四川
    '绵阳', '德阳', '宜宾', '南充', '泸州', '达州', '乐山', '内江', '自贡',
    # 其他
    '三亚', '大理', '丽江', '咸阳', '延安', '宝鸡', '九江', '赣州',
    '上饶', '景德镇', '遵义', '六盘水', '毕节', '铜仁',
    '汕头', '汕尾', '阳江', '茂名', '肇庆', '清远', '韶关', '河源',
]

CITY_REGEX = re.compile('|'.join(CITY_PATTERNS))


def extract_cities(text: str) -> str:
    """从文本中提取城市名，返回逗号分隔的去重列表"""
    if pd.isna(text) or not text:
        return None
    found = set()
    # 项目名称中提取
    matches = CITY_REGEX.findall(str(text))
    for m in matches:
        found.add(m)

    if not found:
        return None
    return ','.join(sorted(found))


# ============================================================
# 数据库构建
# ============================================================

def build_database(
    excel_basic: str,
    excel_fee: str,
    db_path: str,
    trading_codes: Optional[set] = None,
) -> tuple:
    """
    从 Excel 构建 SQLite 数据库

    参数
    ----
    excel_basic : REITs基本信息.xlsx 路径
    excel_fee : REITs基金费率.xlsx 路径
    db_path : SQLite 数据库输出路径
    trading_codes : 有交易数据的代码集合（81只回测用），用于标记 has_trading_data

    返回
    ----
    (reits_basic_rows, fees_rows)
    """
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)

    # ---- 1. 基本信息表 ----
    df_basic = pd.read_excel(excel_basic, sheet_name='sheet1')
    df_basic = df_basic[df_basic['代码'].notna()].copy()

    # 列映射
    col_map = {
        '代码': 'code', 'REITs名称': 'name', '基金名称': 'full_name',
        '上市日期': 'list_date', '成立日期': 'establish_date',
        '运作方式': 'operation_mode', '交易场所': 'exchange',
        '存续期限': 'duration_years',
        '首次募集份额(亿份)': 'initial_shares',
        '首次募集认购金额(亿元)': 'initial_amount',
        '扩募后总份额(亿份)': 'expanded_shares',
        '规模(亿元)': 'scale',
        '最新场内红利发放日': 'dividend_date',
        '最新分红率(%)': 'dividend_rate',
        '管理费率': 'mgmt_fee_model', '托管费': 'custodian_fee',
        '原始权益人': 'original_owner', '基金经理': 'fund_manager',
        '基金管理人': 'fund_company', '基金托管人': 'custodian_bank',
        '资产支持证券管理人': 'abs_manager', '资产支持证券名称': 'abs_name',
        '项目公司': 'project_company', '项目名称': 'project_name',
        '项目类型': 'project_type', '项目运营方': 'project_operator',
        '基金类型': 'fund_type', '财务顾问': 'financial_advisor',
    }
    df_basic = df_basic.rename(columns=col_map)

    # 🆕 提取城市
    df_basic['city'] = df_basic['project_name'].apply(extract_cities)

    # 🆕 标记是否有交易数据
    if trading_codes is None:
        trading_codes = set()
    df_basic['has_trading_data'] = df_basic['code'].apply(
        lambda c: 1 if c in trading_codes else 0
    )

    # 保留需要的列
    keep_cols = list(col_map.values()) + ['city', 'has_trading_data']
    df_basic = df_basic[[c for c in keep_cols if c in df_basic.columns]]

    # 日期标准化
    for col in ['list_date', 'establish_date', 'dividend_date']:
        if col in df_basic.columns:
            df_basic[col] = pd.to_datetime(df_basic[col], errors='coerce').dt.strftime('%Y-%m-%d')

    df_basic.to_sql('reits_basic', conn, if_exists='replace', index=False)
    conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_code ON reits_basic(code)')
    n_basic = len(df_basic)

    # ---- 2. 费率表 ----
    df_fee = pd.read_excel(excel_fee, sheet_name='sheet1')
    df_fee = df_fee[df_fee['代码'].notna()].copy()
    df_fee = df_fee.rename(columns={
        '代码': 'code', 'REITs简称': 'name',
        '费率类型': 'fee_type', '序号.1': 'fee_order',
        '费率': 'fee_rate', '备注': 'remark',
    })
    fee_cols = ['code', 'fee_type', 'fee_order', 'fee_rate', 'remark']
    df_fee = df_fee[[c for c in fee_cols if c in df_fee.columns]]
    df_fee.to_sql('reits_fees', conn, if_exists='replace', index=False)
    conn.execute('CREATE INDEX IF NOT EXISTS idx_fee_code ON reits_fees(code)')
    n_fee = len(df_fee)

    conn.commit()
    conn.close()

    return n_basic, n_fee


# ============================================================
# 查询接口
# ============================================================

def _get_conn(db_path: str):
    """获取数据库连接"""
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"数据库不存在: {db_path}，请先运行 build_database()")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def query_reits(
    db_path: str,
    project_type: Optional[str] = None,
    city: Optional[str] = None,
    exchange: Optional[str] = None,
    name_contains: Optional[str] = None,
    min_scale: Optional[float] = None,
    max_scale: Optional[float] = None,
    has_trading_data: Optional[bool] = None,
    codes: Optional[List[str]] = None,
) -> pd.DataFrame:
    """
    灵活查询 REITs 基本信息

    参数
    ----
    project_type : 项目类型，如 '产业园区'、'收费公路'
    city : 城市名，模糊匹配（长沙可匹配到「广州,长沙」）
    exchange : 交易场所，如 '上海证券交易所'
    name_contains : 名称模糊搜索
    min_scale / max_scale : 规模范围（亿元）
    has_trading_data : True=仅81只回测集, False=未上市, None=全部
    codes : 指定代码列表

    返回
    ----
    pd.DataFrame
    """
    conn = _get_conn(db_path)
    conditions = []
    params = []

    if project_type:
        conditions.append("project_type = ?")
        params.append(project_type)
    if city:
        conditions.append("city LIKE ?")
        params.append(f"%{city}%")
    if exchange:
        conditions.append("exchange = ?")
        params.append(exchange)
    if name_contains:
        conditions.append("name LIKE ?")
        params.append(f"%{name_contains}%")
    if min_scale is not None:
        conditions.append("scale >= ?")
        params.append(min_scale)
    if max_scale is not None:
        conditions.append("scale <= ?")
        params.append(max_scale)
    if has_trading_data is not None:
        conditions.append("has_trading_data = ?")
        params.append(1 if has_trading_data else 0)
    if codes:
        placeholders = ','.join(['?'] * len(codes))
        conditions.append(f"code IN ({placeholders})")
        params.extend(codes)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    sql = f"SELECT * FROM reits_basic {where} ORDER BY code"
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def query_reits_stats(
    db_path: str,
    group_by: Union[str, List[str]] = 'project_type',
    has_trading_data: Optional[bool] = None,
) -> pd.DataFrame:
    """
    按维度统计 REITs 数量和规模

    参数
    ----
    group_by : 'project_type' / 'city' / 'exchange' 或列表
    has_trading_data : True=仅回测集, None=全部

    返回
    ----
    pd.DataFrame: 分组 | 数量 | 总规模(亿元) | 平均分红率(%) | 有交易数据数
    """
    if isinstance(group_by, str):
        group_by = [group_by]

    conn = _get_conn(db_path)
    conditions = []
    params = []
    if has_trading_data is not None:
        conditions.append("has_trading_data = ?")
        params.append(1 if has_trading_data else 0)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    group_cols = ", ".join(group_by)

    sql = f"""
        SELECT {group_cols},
               COUNT(*) as count,
               ROUND(SUM(scale), 1) as total_scale,
               ROUND(AVG(dividend_rate), 2) as avg_dividend_rate,
               SUM(has_trading_data) as trading_count
        FROM reits_basic
        {where}
        GROUP BY {group_cols}
        ORDER BY count DESC
    """
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


# ============================================================
# 便捷：加载为 DataFrame
# ============================================================

def load_basic_df(db_path: str) -> pd.DataFrame:
    """加载全部基本信息为 DataFrame"""
    conn = _get_conn(db_path)
    df = pd.read_sql_query("SELECT * FROM reits_basic ORDER BY code", conn)
    conn.close()
    return df


def load_fees_df(db_path: str, code: Optional[str] = None) -> pd.DataFrame:
    """加载费率数据"""
    conn = _get_conn(db_path)
    if code:
        df = pd.read_sql_query("SELECT * FROM reits_fees WHERE code = ? ORDER BY fee_type, fee_order", conn, params=[code])
    else:
        df = pd.read_sql_query("SELECT * FROM reits_fees ORDER BY code, fee_type, fee_order", conn)
    conn.close()
    return df
