# 客户报价数据库设计

## 架构

单机桌面应用，使用 PyQt6、SQLite、pandas、openpyxl。本机数据在 `data/quotations.db`，不依赖网络或登录。

| 模块 | 职责 |
| --- | --- |
| `src/gui/main_window.py` | 查询、结果多选、历史、导入和编辑界面 |
| `src/gui/styles.py` / `icons.py` | Qt 样式和本地图标 |
| `src/database/models.py` / `db_manager.py` | 数据对象、SQLite 表结构、迁移和 CRUD |
| `src/services/quotation_service.py` | 查询和业务操作入口 |
| `src/services/excel_service.py` | Excel 校验、读取、导出和模板 |
| `src/services/merge_service.py` | 多文件导入预览、历史去重和写入 |
| `src/utils/config.py` | 数据库路径、Excel 列、币种选项 |
| `tests/test_functional.py` | 临时数据库和 Qt 回归测试 |
| `tools/preview_gui.py` | 临时数据下的真实界面截图 |

GUI 的查询通过 `QuotationService`，增删改和历史当前直接使用数据库管理器；导入预览和写入通过 `MergeService`。尚未把 GUI 的全部操作统一到业务层。

## 数据模型与迁移

`quotations` 每行是一条历史报价；同件号和供应商允许多条记录。

| 字段 | 类型与用途 |
| --- | --- |
| id | INTEGER PRIMARY KEY AUTOINCREMENT |
| part_number | TEXT NOT NULL，件号 |
| part_name_cn / part_name_en | TEXT，中外文品名 |
| customer_name / supplier_name | TEXT，客户与供应商，其中供应商必填 |
| supplier_price | REAL NOT NULL，供应商金额 |
| supplier_currency | TEXT NOT NULL，供应商金额的 CNY / USD 币种 |
| my_price | REAL，可空；0 与未填写不同 |
| my_currency | TEXT NOT NULL，我的金额的 CNY / USD 币种 |
| source_type / quote_date / source_file | 来源类型、报价日期、订单来源 |
| created_at / updated_at | TIMESTAMP，创建和最后更新时间 |

字段次序与表格、Excel 保持一致：供应商金额后紧跟供应商币种，我的金额后紧跟我的币种。件号、中外文品名、供应商及报价日期有索引。金额以 REAL / float 保存，UI 显示两位小数；数据库日期写作 `YYYY-MM-DD`，读取兼容旧版 ISO 时间戳。

如果打开的是旧版统一 `currency` 表，首次启动会用 SQLite 在线备份创建 `quotations.db.currency-时间戳.bak`，随后在事务中重建表，把旧值同时填入两个币种字段并移除旧列，保留 ID、其他字段、自增序号、时间戳及已有索引/触发器。重复启动不会再次迁移。不要在程序运行中手工修改数据库。

## 查询及界面

件号精确匹配，品名同时模糊搜索中文和外文；条件同时填写时为 AND。单一工作区显示全部币种，不再有统一币种下拉框或人民币/美金页签。结果按报价日期、创建时间、ID 倒序；清空后立即查询全部，刷新时清除旧选中状态与历史。

表格整行多选，结果工具栏显示选中数量，复选框提供未选/半选/全选；单选时允许编辑并显示同件号、同供应商的所有历史（每项金额使用自身币种），多选时禁用编辑并清空历史。双击记录编辑被双击行。导出选中只取选中行，导出全部取当前查询结果；取消保存不写文件。

批量删除按记录 ID 去重，使用 `executemany` 在单个 SQLite 事务中执行，异常时整批回滚；确认框默认“否”，失败保持选择，成功按原查询条件刷新。对未选中的同件号记录没有影响。

界面为浅灰工作区、白色全宽数据区、绿色主操作、蓝色币种及计数、红色危险操作。窗口默认 1440 x 900，最小 1000 x 680；表格可调列宽并水平滚动，历史面板可拖动分隔线。

## Excel 规则

Excel 有 12 列，金额与对应币种相邻。件号、供应商、供应商报价为必填；供应商报价为有限正数，我的报价允许为 0。两项币种均允许 CNY / USD，空白默认 CNY；如果旧 Excel 只有“币种”列则分别填入两个新字段，新列有值时优先使用新列。非法金额、日期、币种逐行报告，合法行继续处理。输入件号按文本读取，保留文本前导零。

按件号、供应商、供应商报价币种分组；供应商金额、我的金额及我的币种均相同的记录跳过，任一变化追加历史。文件内部、跨文件和数据库已有历史都参与去重。预览与导入共享判定规则，预览不写数据库；每个文件独立提交，不保证跨文件原子性。仅改动客户名称、品名或来源时不会覆盖相同报价，需通过编辑维护。实际文件名优先成为来源。

模板说明独立放在第二工作表；新模板/导出都不包含旧“币种”列。Excel 导出没有 ID 与时间戳，不能代替完整数据库备份。

## 边界与验证

```bash
venv/bin/python -m unittest discover -s tests -v
venv/bin/python tools/preview_gui.py docs/images
```

测试和截图使用临时数据库，不修改用户报价。应用没有网络同步、权限管理、撤销、分页、定期自动备份或后台导入线程，数据量很大时可能阻塞界面。文件选择提供 `.xls`，但项目未保证安装其读取引擎；推荐 `.xlsx`。
