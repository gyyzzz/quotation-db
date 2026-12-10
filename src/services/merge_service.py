"""
导入合并逻辑服务
"""
from typing import List, Dict, Tuple
from datetime import datetime
from pathlib import Path

from src.database.models import Quotation, ImportResult
from src.database.db_manager import DatabaseManager
from src.services.excel_service import ExcelService


class MergeService:
    """导入合并服务"""

    def __init__(self, db: DatabaseManager = None, excel_service: ExcelService = None):
        self.db = db or DatabaseManager()
        self.excel_service = excel_service or ExcelService()

    def import_from_excel(self,
                          file_path: str,
                          sheet_name: str = None) -> ImportResult:
        """
        从Excel导入数据，应用合并逻辑

        合并逻辑：
        1. 相同件号+供应商+供应商币种+两项报价及我的币种相同 → 跳过
        2. 同组报价或我的币种变化 → 追加历史记录
        3. 相同件号+不同供应商 → 追加新记录

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称

        Returns:
            ImportResult 导入结果
        """
        result = ImportResult()

        # 读取Excel
        rows, errors = self.excel_service.read_excel(file_path, sheet_name)
        result.errors = errors

        if not rows:
            return result

        result.total_rows = len(rows)

        # 获取文件名作为来源
        source_file = Path(file_path).name if file_path else ""
        quotations_to_insert, _, stats = self._prepare_import(rows, source_file)
        result.inserted = stats['new']
        result.skipped_same_price = stats['same_price']
        result.updated = stats['price_changed']

        # 批量插入
        if quotations_to_insert:
            self.db.insert_batch(quotations_to_insert)

        return result

    def import_multiple_files(self, file_paths: List[str]) -> Dict:
        """
        批量导入多个Excel文件

        Args:
            file_paths: Excel文件路径列表

        Returns:
            {'total_files': int, 'results': [ImportResult, ...], 'summary': dict}
        """
        results = []
        summary = {
            'total_rows': 0,
            'total_inserted': 0,
            'total_skipped': 0,
            'total_updated': 0,
            'total_errors': 0,
        }

        for file_path in file_paths:
            result = self.import_from_excel(file_path)
            results.append({
                'file': Path(file_path).name,
                'result': result
            })

            # 累计统计
            summary['total_rows'] += result.total_rows
            summary['total_inserted'] += result.inserted
            summary['total_skipped'] += result.skipped_same_price
            summary['total_updated'] += result.updated
            summary['total_errors'] += len(result.errors)

        return {
            'total_files': len(file_paths),
            'results': results,
            'summary': summary
        }

    def preview_import(self, file_path: str) -> Dict:
        """
        预览导入数据（不实际导入）

        Args:
            file_path: Excel文件路径

        Returns:
            预览数据字典
        """
        return self.preview_multiple_files([file_path])[0]

    def preview_multiple_files(self, file_paths: List[str]) -> List[Dict]:
        """按实际导入顺序预览，文件之间共享待导入的报价。"""
        known_prices = {}
        latest_prices = {}
        previews = []
        for file_path in file_paths:
            rows, errors = self.excel_service.read_excel(file_path)
            _, preview_data, stats = self._prepare_import(
                rows, Path(file_path).name, known_prices, latest_prices
            )
            previews.append({
                'total_rows': len(rows),
                'rows': preview_data[:100],
                'stats': stats,
                'errors': errors,
            })
        return previews

    def _prepare_import(self, rows: List[Dict], source_file: str,
                        known_prices: Dict = None, latest_prices: Dict = None):
        """预览与导入共用去重规则，并计入同一文件内待写入的记录。"""
        quotations = []
        preview_data = []
        if known_prices is None:
            known_prices = {}
        if latest_prices is None:
            latest_prices = {}
        stats = {
            'new': 0,
            'same_price': 0,
            'price_changed': 0,
        }

        for row in rows:
            quotation = self.excel_service.row_to_quotation(row, source_file)
            key = (quotation.part_number, quotation.supplier_name, quotation.supplier_currency)
            if key not in known_prices:
                history = self.db.get_history(*key)
                known_prices[key] = {self._price_key(record) for record in history}
                latest_prices[key] = history[0].supplier_price if history else None

            prices = known_prices[key]
            old_price = latest_prices[key]
            price_key = self._price_key(quotation)
            if price_key in prices:
                status = 'same_price'
            else:
                status = 'price_changed' if prices else 'new'
                quotations.append(quotation)
                prices.add(price_key)
                latest_prices[key] = quotation.supplier_price
            stats[status] += 1
            preview_data.append({
                'part_number': quotation.part_number,
                'supplier_name': quotation.supplier_name,
                'supplier_price': quotation.supplier_price,
                'supplier_currency': quotation.supplier_currency,
                'my_price': quotation.my_price,
                'my_currency': quotation.my_currency,
                'status': status,
                'old_price': old_price,
            })

        return quotations, preview_data, stats

    @staticmethod
    def _price_key(quotation):
        return quotation.supplier_price, quotation.my_price, quotation.my_currency


# 创建全局服务实例
merge_service = MergeService()
