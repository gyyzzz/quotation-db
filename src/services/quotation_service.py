"""
报价业务逻辑服务
"""
from typing import List, Optional
from datetime import datetime

from src.database.db_manager import db
from src.database.models import Quotation, ImportResult


class QuotationService:
    """报价业务逻辑服务"""

    def __init__(self, database=None):
        self.db = database or db

    # ==================== 查询服务 ====================

    def search(self,
               part_number: str = None,
               part_name: str = None) -> List[Quotation]:
        """
        综合搜索

        Args:
            part_number: 件号（精确匹配）
            part_name: 品名（模糊匹配）

        Returns:
            报价记录列表
        """
        return self.db.search(part_number, part_name)

    def get_part_suppliers(self, part_number: str) -> List[dict]:
        """
        获取指定件号的所有供应商报价对比

        Args:
            part_number: 件号

        Returns:
            [{'supplier_name': str, 'supplier_price': float, 'quote_date': str}, ...]
        """
        suppliers = self.db.get_suppliers_for_part(part_number)
        return [
            {
                'supplier_name': s[0],
                'supplier_price': s[1],
                'quote_date': s[2],
                'supplier_currency': s[3],
            }
            for s in suppliers
        ]

    def get_price_history(self, part_number: str, supplier_name: str = None) -> List[dict]:
        """
        获取价格历史变化

        Args:
            part_number: 件号
            supplier_name: 供应商名称（可选）

        Returns:
            历史记录列表
        """
        records = self.db.get_history(part_number, supplier_name)
        return [r.to_dict() for r in records]

    def get_statistics(self) -> dict:
        """
        获取统计数据

        Returns:
            统计数据字典
        """
        total_count = self.db.count_records()
        return {
            'total_records': total_count,
        }

    # ==================== 记录管理 ====================

    def add_quotation(self,
                      part_number: str,
                      supplier_name: str,
                      supplier_price: float,
                      part_name_cn: str = "",
                      part_name_en: str = "",
                      customer_name: str = "",
                      my_price: float = None,
                      supplier_currency: str = "CNY",
                      my_currency: str = "CNY",
                      source_type: str = "",
                      quote_date: datetime = None,
                      source_file: str = "") -> int:
        """
        添加报价记录

        Args:
            各种字段...

        Returns:
            新记录ID
        """
        quotation = Quotation(
            part_number=part_number,
            part_name_cn=part_name_cn,
            part_name_en=part_name_en,
            customer_name=customer_name,
            supplier_name=supplier_name,
            supplier_price=supplier_price,
            my_price=my_price,
            supplier_currency=supplier_currency,
            my_currency=my_currency,
            source_type=source_type,
            quote_date=quote_date,
            source_file=source_file,
        )
        return self.db.insert(quotation)

    def update_quotation(self, quotation: Quotation) -> bool:
        """
        更新报价记录

        Args:
            quotation: 报价记录对象

        Returns:
            是否成功
        """
        return self.db.update(quotation)

    def delete_quotation(self, quotation_id: int) -> bool:
        """
        删除报价记录

        Args:
            quotation_id: 记录ID

        Returns:
            是否成功
        """
        return self.db.delete(quotation_id)

    def check_price_change(self, part_number: str, supplier_name: str, new_price: float,
                           supplier_currency: str = "CNY") -> Optional[dict]:
        """
        检查价格是否变化

        Args:
            part_number: 件号
            supplier_name: 供应商名称
            new_price: 新价格

        Returns:
            {'changed': bool, 'old_price': float, 'change_percent': float} 或 None
        """
        existing = self.db.check_exists(part_number, supplier_name, supplier_currency)
        if existing is None:
            return None

        if existing.supplier_price == new_price:
            return {'changed': False, 'old_price': existing.supplier_price, 'change_percent': 0}

        change_percent = (((new_price - existing.supplier_price) / existing.supplier_price) * 100
                          if existing.supplier_price else None)
        return {
            'changed': True,
            'old_price': existing.supplier_price,
            'change_percent': round(change_percent, 2) if change_percent is not None else None
        }


# 创建全局服务实例
quotation_service = QuotationService()
