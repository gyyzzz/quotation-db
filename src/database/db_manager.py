"""
数据库管理器 - SQLite数据库CRUD操作
"""
import sqlite3
from datetime import datetime
from typing import List, Optional, Tuple
from contextlib import contextmanager
from pathlib import Path

from src.utils.config import DB_PATH
from src.database.models import Quotation, ImportResult


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(DB_PATH)
        self._init_database()

    @contextmanager
    def _get_connection(self):
        """获取数据库连接上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_database(self):
        """初始化数据库表结构"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            columns = {row['name'] for row in cursor.execute("PRAGMA table_info(quotations)")}
            if 'currency' in columns:
                self._migrate_currencies(conn)
            self._create_table(conn)

            # 创建索引
            for column in ('part_number', 'part_name_cn', 'part_name_en',
                           'quote_date', 'supplier_name'):
                cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{column} ON quotations({column})")
            conn.commit()

    @staticmethod
    def _create_table(conn, table="quotations"):
        conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {table} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    part_number TEXT NOT NULL,
                    part_name_cn TEXT,
                    part_name_en TEXT,
                    customer_name TEXT,
                    supplier_name TEXT NOT NULL,
                    supplier_price REAL NOT NULL,
                    supplier_currency TEXT NOT NULL DEFAULT 'CNY',
                    my_price REAL,
                    my_currency TEXT NOT NULL DEFAULT 'CNY',
                    source_type TEXT,
                    quote_date DATE,
                    source_file TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def _migrate_currencies(self, conn):
        """备份旧库后原子替换表，保留 ID、时间戳及自增序号。"""
        backup_path = Path(f"{self.db_path}.currency-{datetime.now():%Y%m%d%H%M%S%f}.bak")
        backup = sqlite3.connect(backup_path)
        try:
            conn.backup(backup)
        finally:
            backup.close()
        schema = conn.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name = 'quotations' "
            "AND type IN ('index', 'trigger') AND sql IS NOT NULL"
        ).fetchall()
        sequence = conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'quotations'"
        ).fetchone()
        fields = ('id', 'part_number', 'part_name_cn', 'part_name_en', 'customer_name',
                  'supplier_name', 'supplier_price', 'supplier_currency', 'my_price',
                  'my_currency', 'source_type', 'quote_date', 'source_file',
                  'created_at', 'updated_at')
        legacy_currency = "COALESCE(NULLIF(TRIM(currency), ''), 'CNY')"
        sources = [legacy_currency if field in ('supplier_currency', 'my_currency')
                   else field for field in fields]
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            self._create_table(conn, "quotations_currency_migration")
            conn.execute(
                f"INSERT INTO quotations_currency_migration ({', '.join(fields)}) "
                f"SELECT {', '.join(sources)} FROM quotations"
            )
            conn.execute("DROP TABLE quotations")
            conn.execute("ALTER TABLE quotations_currency_migration RENAME TO quotations")
            if sequence:
                conn.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) WHERE name = 'quotations'",
                             (sequence[0],))
            for row in schema:
                conn.execute(row['sql'])

    # ==================== 查询操作 ====================

    def search(self, part_number: str = None, part_name: str = None,
               supplier_currency: str = None, limit: int = None,
               supplier_name: str = None) -> List[Quotation]:
        """按所有已填写的条件查询；空条件返回全部记录。"""
        conditions = []
        parameters = []
        if part_number and part_number.strip():
            conditions.append("part_number = ?")
            parameters.append(part_number.strip())
        if part_name and part_name.strip():
            conditions.append("(part_name_cn LIKE ? OR part_name_en LIKE ?)")
            pattern = f"%{part_name.strip()}%"
            parameters.extend([pattern, pattern])
        if supplier_currency:
            conditions.append("supplier_currency = ?")
            parameters.append(supplier_currency)
        if supplier_name:
            conditions.append("supplier_name = ?")
            parameters.append(supplier_name)
        sql = "SELECT * FROM quotations"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY date(quote_date) DESC, created_at DESC, id DESC"
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(limit)
        with self._get_connection() as conn:
            return [self._row_to_quotation(row) for row in conn.execute(sql, parameters)]

    def query_by_part_number(self, part_number: str, supplier_currency: str = None) -> List[Quotation]:
        """
        按件号精确查询

        Args:
            part_number: 件号
            supplier_currency: 供应商报价币种筛选（可选）

        Returns:
            报价记录列表，按日期倒序
        """
        return self.search(part_number=part_number, supplier_currency=supplier_currency)

    def query_by_part_name(self, keyword: str, supplier_currency: str = None) -> List[Quotation]:
        """
        按品名模糊查询

        Args:
            keyword: 品名关键词
            supplier_currency: 供应商报价币种筛选（可选）

        Returns:
            报价记录列表，按日期倒序
        """
        return self.search(part_name=keyword, supplier_currency=supplier_currency)

    def query_all(self, supplier_currency: str = None, limit: int = 1000) -> List[Quotation]:
        """
        查询所有记录

        Args:
            supplier_currency: 供应商报价币种筛选（可选）
            limit: 返回数量限制

        Returns:
            报价记录列表
        """
        return self.search(supplier_currency=supplier_currency, limit=limit)

    def get_history(self, part_number: str, supplier_name: str = None,
                    supplier_currency: str = None) -> List[Quotation]:
        """
        获取指定件号的历史报价记录

        Args:
            part_number: 件号
            supplier_name: 供应商名称（可选，不指定则返回所有供应商）
            supplier_currency: 供应商报价币种筛选（可选）

        Returns:
            历史报价记录列表，按日期倒序
        """
        return self.search(part_number=part_number, supplier_currency=supplier_currency,
                           supplier_name=supplier_name)

    def get_suppliers_for_part(self, part_number: str) -> List[Tuple[str, float, str, str]]:
        """
        获取指定件号的所有供应商及其报价

        Args:
            part_number: 件号

        Returns:
            [(供应商名称, 最新报价, 日期, 供应商报价币种), ...]
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT supplier_name, supplier_price, quote_date, supplier_currency
                FROM quotations
                WHERE part_number = ?
                ORDER BY date(quote_date) DESC, created_at DESC, id DESC
            """, (part_number,))

            # 按供应商去重，只取每个供应商的最新报价
            seen = set()
            result = []
            for row in cursor.fetchall():
                key = (row[0], row[3])
                if key not in seen:
                    seen.add(key)
                    result.append(tuple(row))
            return result

    def count_records(self, supplier_currency: str = None) -> int:
        """
        统计记录总数

        Args:
            supplier_currency: 供应商报价币种筛选（可选）

        Returns:
            记录总数
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if supplier_currency:
                cursor.execute(
                    "SELECT COUNT(*) FROM quotations WHERE supplier_currency = ?",
                    (supplier_currency,)
                )
            else:
                cursor.execute("SELECT COUNT(*) FROM quotations")
            return cursor.fetchone()[0]

    # ==================== 插入操作 ====================

    def insert(self, quotation: Quotation) -> int:
        """
        插入一条报价记录

        Args:
            quotation: 报价记录

        Returns:
            新记录的ID
        """
        # 格式化日期
        quote_date_str = self._format_date(quotation.quote_date)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO quotations (
                    part_number, part_name_cn, part_name_en, customer_name,
                    supplier_name, supplier_price, supplier_currency, my_price, my_currency,
                    source_type, quote_date, source_file
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                quotation.part_number,
                quotation.part_name_cn,
                quotation.part_name_en,
                quotation.customer_name,
                quotation.supplier_name,
                quotation.supplier_price,
                quotation.supplier_currency,
                quotation.my_price,
                quotation.my_currency,
                quotation.source_type,
                quote_date_str,
                quotation.source_file,
            ))
            conn.commit()
            return cursor.lastrowid

    def insert_batch(self, quotations: List[Quotation]) -> int:
        """
        批量插入报价记录

        Args:
            quotations: 报价记录列表

        Returns:
            插入的记录数
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            data = [
                (
                    q.part_number, q.part_name_cn, q.part_name_en, q.customer_name,
                    q.supplier_name, q.supplier_price, q.supplier_currency, q.my_price, q.my_currency,
                    q.source_type,
                    self._format_date(q.quote_date),
                    q.source_file,
                )
                for q in quotations
            ]
            cursor.executemany("""
                INSERT INTO quotations (
                    part_number, part_name_cn, part_name_en, customer_name,
                    supplier_name, supplier_price, supplier_currency, my_price, my_currency,
                    source_type, quote_date, source_file
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, data)
            conn.commit()
            return len(quotations)

    # ==================== 更新操作 ====================

    def update(self, quotation: Quotation) -> bool:
        """
        更新一条报价记录

        Args:
            quotation: 报价记录（必须包含id）

        Returns:
            是否更新成功
        """
        if quotation.id is None:
            return False

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE quotations SET
                    part_number = ?, part_name_cn = ?, part_name_en = ?,
                    customer_name = ?, supplier_name = ?, supplier_price = ?,
                    supplier_currency = ?, my_price = ?, my_currency = ?, source_type = ?,
                    quote_date = ?, source_file = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                quotation.part_number, quotation.part_name_cn, quotation.part_name_en,
                quotation.customer_name, quotation.supplier_name, quotation.supplier_price,
                quotation.supplier_currency, quotation.my_price, quotation.my_currency, quotation.source_type,
                self._format_date(quotation.quote_date),
                quotation.source_file, quotation.id,
            ))
            conn.commit()
            return cursor.rowcount > 0

    # ==================== 删除操作 ====================

    def delete(self, quotation_id: int) -> bool:
        """
        删除一条报价记录

        Args:
            quotation_id: 记录ID

        Returns:
            是否删除成功
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM quotations WHERE id = ?", (quotation_id,))
            conn.commit()
            return cursor.rowcount > 0

    def delete_by_part_number(self, part_number: str) -> int:
        """
        删除指定件号的所有记录

        Args:
            part_number: 件号

        Returns:
            删除的记录数
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM quotations WHERE part_number = ?", (part_number,))
            conn.commit()
            return cursor.rowcount

    def delete_batch(self, quotation_ids: List[int]) -> int:
        """按记录 ID 在同一事务中删除；任何一条失败则回滚。"""
        identifiers = list(dict.fromkeys(quotation_ids))
        if not identifiers:
            return 0
        with self._get_connection() as conn:
            with conn:
                cursor = conn.executemany(
                    "DELETE FROM quotations WHERE id = ?",
                    [(identifier,) for identifier in identifiers],
                )
            return cursor.rowcount

    # ==================== 辅助方法 ====================

    def check_exists(self, part_number: str, supplier_name: str,
                     supplier_currency: str = None) -> Optional[Quotation]:
        """
        检查指定件号+供应商是否存在记录

        Args:
            part_number: 件号
            supplier_name: 供应商名称

        Returns:
            存在则返回最新记录，否则返回None
        """
        records = self.search(part_number=part_number, supplier_currency=supplier_currency,
                              supplier_name=supplier_name, limit=1)
        return records[0] if records else None

    def _row_to_quotation(self, row: sqlite3.Row) -> Quotation:
        """将数据库行转换为Quotation对象"""
        return Quotation(
            id=row["id"],
            part_number=row["part_number"],
            part_name_cn=row["part_name_cn"] or "",
            part_name_en=row["part_name_en"] or "",
            customer_name=row["customer_name"] or "",
            supplier_name=row["supplier_name"],
            supplier_price=row["supplier_price"],
            my_price=row["my_price"],
            supplier_currency=row["supplier_currency"],
            my_currency=row["my_currency"],
            source_type=row["source_type"] or "",
            quote_date=self._parse_date(row["quote_date"]),
            source_file=row["source_file"] or "",
            created_at=self._parse_datetime(row["created_at"]),
            updated_at=self._parse_datetime(row["updated_at"]),
        )

    @staticmethod
    def _format_date(value) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.date().isoformat()
        parsed = DatabaseManager._parse_date(str(value))
        return parsed.date().isoformat() if parsed else None

    @staticmethod
    def _parse_date(date_str: str) -> Optional[datetime]:
        """解析日期字符串"""
        if not date_str:
            return None
        try:
            parsed = datetime.fromisoformat(date_str)
            return datetime(parsed.year, parsed.month, parsed.day)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_datetime(datetime_str: str) -> Optional[datetime]:
        """解析日期时间字符串"""
        if not datetime_str:
            return None
        try:
            return datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None


# 创建全局数据库实例
db = DatabaseManager()
