"""
配置文件 - 定义应用配置和常量
"""
import os
from pathlib import Path

# 应用信息
APP_NAME = "客户报价数据库管理系统"
APP_VERSION = "1.0.0"

# 数据库配置
DB_DIR = Path(__file__).parent.parent.parent / "data"
DB_PATH = DB_DIR / "quotations.db"

# 确保数据目录存在
DB_DIR.mkdir(parents=True, exist_ok=True)

# Excel导入模板列名
EXCEL_COLUMNS = [
    "件号",          # 必填
    "品名中文",      # 可选
    "品名外文",      # 可选
    "客户名称",      # 可选
    "供应商名称",    # 必填
    "供应商报价",    # 必填
    "供应商报价币种",  # 可选，默认 CNY
    "我的报价",      # 可选
    "我的报价币种",  # 可选，默认 CNY
    "原厂副厂",      # 可选
    "报价日期",      # 可选
    "来源订单",      # 可选
]

# 必填列
REQUIRED_COLUMNS = ["件号", "供应商名称", "供应商报价"]

# 币种选项
CURRENCY_OPTIONS = ["CNY", "USD"]

# 原厂副厂选项
SOURCE_TYPE_OPTIONS = ["原厂", "副厂"]

# 分页配置
PAGE_SIZE = 100

# 查询结果最大返回数
MAX_QUERY_RESULTS = 10000
