"""
Excel导入导出服务
"""
import os
import math
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils.datetime import from_excel

from src.database.models import Quotation, ImportResult
from src.utils.config import EXCEL_COLUMNS, REQUIRED_COLUMNS, CURRENCY_OPTIONS


class ExcelService:
    """Excel导入导出服务"""

    def __init__(self):
        self.columns = EXCEL_COLUMNS
        self.required_columns = REQUIRED_COLUMNS

    # ==================== 导入功能 ====================

    def read_excel(self, file_path: str, sheet_name: str = None) -> Tuple[List[Dict], List[str]]:
        """
        读取Excel文件

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称（可选，默认第一个）

        Returns:
            (数据行列表, 错误信息列表)
        """
        errors = []
        rows = []

        try:
            # 读取Excel
            df = pd.read_excel(file_path, sheet_name=sheet_name or 0,
                               dtype=str, keep_default_na=False)
            df.columns = [str(column).strip() for column in df.columns]

            # 检查列名是否存在
            missing_columns = set(self.required_columns) - set(df.columns)
            if missing_columns:
                errors.append(f"缺少必填列: {', '.join(missing_columns)}")
                return rows, errors

            # 转换为字典列表
            for idx, row in df.iterrows():
                row_data = row.to_dict()
                if all(self._is_blank(value) for value in row_data.values()):
                    continue

                # 检查必填字段
                row_errors = self._validate_row(row_data, idx + 2)  # Excel行号从2开始（第1行是标题）
                if row_errors:
                    errors.extend(row_errors)
                    continue

                # 清理数据
                row_data = self._clean_row_data(row_data)
                rows.append(row_data)

            return rows, errors

        except Exception as e:
            errors.append(f"读取Excel文件失败: {str(e)}")
            return rows, errors

    def _validate_row(self, row: Dict, row_num: int) -> List[str]:
        """验证行数据"""
        errors = []

        # 检查必填字段
        for col in self.required_columns:
            value = row.get(col)
            if self._is_blank(value):
                errors.append(f"第{row_num}行: 缺少必填字段 '{col}'")

        # 检查数值字段
        for column in ["供应商报价", "我的报价"]:
            value = row.get(column)
            if self._is_blank(value):
                continue
            try:
                price = float(value)
                if not math.isfinite(price) or price < 0 or (column == "供应商报价" and price == 0):
                    raise ValueError
            except (ValueError, TypeError):
                errors.append(f"第{row_num}行: '{column}' 不是有效的报价金额")

        date_value = row.get("报价日期")
        if not self._is_blank(date_value) and self._parse_excel_date(date_value) is None:
            errors.append(f"第{row_num}行: '报价日期' 不是有效的日期")
        for column in ("供应商报价币种", "我的报价币种"):
            currency = self._row_currency(row, column)
            if currency not in CURRENCY_OPTIONS:
                errors.append(f"第{row_num}行: '{column}' 必须为 CNY 或 USD")

        return errors

    def _clean_row_data(self, row: Dict) -> Dict:
        """清理行数据"""
        cleaned = {}

        for col in self.columns:
            value = row.get(col)
            if col in ("供应商报价币种", "我的报价币种"):
                cleaned[col] = self._row_currency(row, col)
                continue

            # 处理NaN
            if self._is_blank(value):
                cleaned[col] = None
                continue

            # 处理数值
            if col in ["供应商报价", "我的报价"]:
                cleaned[col] = float(value)
            # 处理日期
            elif col == "报价日期":
                cleaned[col] = self._parse_excel_date(value)
            elif isinstance(value, str):
                cleaned[col] = value.strip()
            else:
                cleaned[col] = value

        return cleaned

    def _row_currency(self, row, column):
        """仅在读取旧文件时兼容统一币种，新字段优先。"""
        value = row.get(column)
        if self._is_blank(value):
            value = row.get("币种")
        return "CNY" if self._is_blank(value) else str(value).strip().upper()

    @staticmethod
    def _is_blank(value) -> bool:
        return value is None or pd.isna(value) or (isinstance(value, str) and not value.strip())

    def _parse_excel_date(self, value) -> Optional[datetime]:
        """解析Excel日期"""
        if pd.isna(value) or value is None:
            return None

        # 如果已经是datetime对象
        if isinstance(value, datetime):
            return value

        # 尝试解析字符串
        if isinstance(value, str):
            value = value.strip()
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                pass
            for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日"]:
                try:
                    return datetime.strptime(value, fmt)
                except ValueError:
                    continue

        # 尝试解析Excel数字日期
        try:
            parsed = from_excel(float(value))
            return parsed if isinstance(parsed, datetime) else None
        except (ValueError, TypeError, OverflowError):
            return None

    def row_to_quotation(self, row: Dict, source_file: str = "") -> Quotation:
        """
        将行数据转换为Quotation对象

        Args:
            row: 行数据字典
            source_file: 来源文件名

        Returns:
            Quotation对象
        """
        return Quotation(
            part_number=str(row.get("件号", "")),
            part_name_cn=row.get("品名中文") or "",
            part_name_en=row.get("品名外文") or "",
            customer_name=row.get("客户名称") or "",
            supplier_name=str(row.get("供应商名称", "")),
            supplier_price=float(row.get("供应商报价", 0)),
            my_price=row.get("我的报价"),
            supplier_currency=self._row_currency(row, "供应商报价币种"),
            my_currency=self._row_currency(row, "我的报价币种"),
            source_type=row.get("原厂副厂") or "",
            quote_date=row.get("报价日期"),
            source_file=source_file or row.get("来源订单") or "",
        )

    # ==================== 导出功能 ====================

    def export_to_excel(self,
                        quotations: List[Quotation],
                        file_path: str,
                        sheet_name: str = "报价记录") -> bool:
        """
        导出报价记录到Excel

        Args:
            quotations: 报价记录列表
            file_path: 导出文件路径
            sheet_name: 工作表名称

        Returns:
            是否成功
        """
        try:
            # 创建工作簿
            wb = Workbook()
            ws = wb.active
            ws.title = sheet_name

            # 写入表头
            header_style = Font(bold=True)
            for col_idx, col_name in enumerate(self.columns, 1):
                cell = ws.cell(row=1, column=col_idx, value=col_name)
                cell.font = header_style
                cell.alignment = Alignment(horizontal='center')

            # 写入数据
            for row_idx, q in enumerate(quotations, 2):
                ws.cell(row=row_idx, column=1, value=q.part_number)
                ws.cell(row=row_idx, column=2, value=q.part_name_cn)
                ws.cell(row=row_idx, column=3, value=q.part_name_en)
                ws.cell(row=row_idx, column=4, value=q.customer_name)
                ws.cell(row=row_idx, column=5, value=q.supplier_name)
                ws.cell(row=row_idx, column=6, value=q.supplier_price)
                ws.cell(row=row_idx, column=7, value=q.supplier_currency)
                ws.cell(row=row_idx, column=8, value=q.my_price)
                ws.cell(row=row_idx, column=9, value=q.my_currency)
                ws.cell(row=row_idx, column=10, value=q.source_type)
                ws.cell(row=row_idx, column=11, value=q.quote_date.strftime("%Y-%m-%d") if q.quote_date else "")
                ws.cell(row=row_idx, column=12, value=q.source_file)

            # 自动调整列宽
            for col_idx in range(1, len(self.columns) + 1):
                max_length = 0
                column_letter = ws.cell(row=1, column=col_idx).column_letter
                for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
                    cell = row[0]
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                ws.column_dimensions[column_letter].width = min(max_length + 2, 50)

            # 保存文件
            wb.save(file_path)
            wb.close()
            return True

        except Exception as e:
            print(f"导出Excel失败: {str(e)}")
            return False

    def generate_template(self, file_path: str) -> bool:
        """
        生成导入模板

        Args:
            file_path: 模板文件路径

        Returns:
            是否成功
        """
        try:
            wb = Workbook()
            ws = wb.active
            ws.title = "导入模板"

            # 写入表头
            header_style = Font(bold=True)
            header_fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )

            for col_idx, col_name in enumerate(self.columns, 1):
                cell = ws.cell(row=1, column=col_idx, value=col_name)
                cell.font = header_style
                cell.fill = header_fill
                cell.border = thin_border
                cell.alignment = Alignment(horizontal='center')

                # 标记必填列
                if col_name in self.required_columns:
                    cell.font = Font(bold=True, color="FF0000")

            # 添加示例数据行
            example_data = [
                "PN-001", "齿轮", "Gear", "客户A", "供应商A", 100.00, "CNY", 25.00, "USD", "原厂", "2026-12-10", "订单001.xlsx"
            ]
            for col_idx, value in enumerate(example_data, 1):
                cell = ws.cell(row=2, column=col_idx, value=value)
                cell.border = thin_border

            instructions = wb.create_sheet("填写说明")
            instructions.append(["红色列名为必填字段；请删除或替换示例行后填写报价。"])
            instructions.append(["报价日期格式：YYYY-MM-DD（如 2024-01-15）"])
            instructions.append(["原厂副厂填写：原厂 或 副厂"])
            instructions.append(["供应商报价币种、我的报价币种分别填写 CNY 或 USD；留空默认 CNY。"])
            instructions.column_dimensions["A"].width = 80

            # 自动调整列宽
            for col_idx in range(1, len(self.columns) + 1):
                column_letter = ws.cell(row=1, column=col_idx).column_letter
                ws.column_dimensions[column_letter].width = 15

            wb.save(file_path)
            wb.close()
            return True

        except Exception as e:
            print(f"生成模板失败: {str(e)}")
            return False


# 创建全局服务实例
excel_service = ExcelService()
