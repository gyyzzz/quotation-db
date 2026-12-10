"""
数据模型定义
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Quotation:
    """报价记录数据模型"""
    id: Optional[int] = None
    part_number: str = ""           # 件号（必填）
    part_name_cn: str = ""          # 品名中文
    part_name_en: str = ""          # 品名外文
    customer_name: str = ""         # 客户名称
    supplier_name: str = ""         # 供应商名称（必填）
    supplier_price: float = 0.0     # 供应商报价（必填）
    supplier_currency: str = "CNY"  # 供应商报价币种
    my_price: Optional[float] = None  # 我的报价
    my_currency: str = "CNY"        # 我的报价币种
    source_type: str = ""           # 原厂/副厂
    quote_date: Optional[datetime] = None  # 报价日期
    source_file: str = ""           # 来源订单文件名
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: dict) -> "Quotation":
        """从字典创建实例"""
        return cls(
            id=data.get("id"),
            part_number=data.get("part_number", ""),
            part_name_cn=data.get("part_name_cn", ""),
            part_name_en=data.get("part_name_en", ""),
            customer_name=data.get("customer_name", ""),
            supplier_name=data.get("supplier_name", ""),
            supplier_price=data.get("supplier_price", 0.0),
            supplier_currency=data.get("supplier_currency", "CNY"),
            my_price=data.get("my_price"),
            my_currency=data.get("my_currency", "CNY"),
            source_type=data.get("source_type", ""),
            quote_date=(datetime.fromisoformat(data["quote_date"])
                        if isinstance(data.get("quote_date"), str) and data["quote_date"]
                        else data.get("quote_date")),
            source_file=data.get("source_file", ""),
            created_at=(datetime.fromisoformat(data["created_at"])
                        if isinstance(data.get("created_at"), str) and data["created_at"]
                        else data.get("created_at")),
            updated_at=(datetime.fromisoformat(data["updated_at"])
                        if isinstance(data.get("updated_at"), str) and data["updated_at"]
                        else data.get("updated_at")),
        )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "part_number": self.part_number,
            "part_name_cn": self.part_name_cn,
            "part_name_en": self.part_name_en,
            "customer_name": self.customer_name,
            "supplier_name": self.supplier_name,
            "supplier_price": self.supplier_price,
            "supplier_currency": self.supplier_currency,
            "my_price": self.my_price,
            "my_currency": self.my_currency,
            "source_type": self.source_type,
            "quote_date": self.quote_date.isoformat() if self.quote_date else None,
            "source_file": self.source_file,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


@dataclass
class ImportResult:
    """导入结果"""
    total_rows: int = 0             # 总行数
    inserted: int = 0               # 新增数
    skipped_same_price: int = 0     # 跳过（相同价格）
    updated: int = 0                # 更新历史数
    errors: list = None             # 错误列表

    def __post_init__(self):
        if self.errors is None:
            self.errors = []

    def to_dict(self) -> dict:
        return {
            "total_rows": self.total_rows,
            "inserted": self.inserted,
            "skipped_same_price": self.skipped_same_price,
            "updated": self.updated,
            "errors": self.errors,
        }
