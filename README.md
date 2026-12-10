# 客户报价数据库管理系统

一个轻量级的桌面数据库应用，用于管理客户询价和供应商报价记录。

## 功能特点

- ✅ 件号精确查询 + 品名模糊搜索
- ✅ 多供应商报价横向对比
- ✅ 历史报价记录（时间线展示）
- ✅ 人民币/美金分表单管理
- ✅ 每周批量导入Excel（几千条）
- ✅ 导出Excel/数据筛选复制
- ✅ 单机桌面应用，支持Windows/macOS

## 技术栈

- Python 3.10+
- PyQt6 (GUI框架)
- SQLite (数据库)
- openpyxl + pandas (Excel处理)
- PyInstaller (打包)

## 安装

### 方式一：下载发布版本

从 [Releases](../../releases) 页面下载对应平台的压缩包，解压后运行。

### 方式二：从源码运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 运行程序
python src/main.py
```

## 使用说明

### Excel导入模板

点击程序中的 **"下载导入模板"** 按钮获取标准模板。

导入Excel时请按以下格式准备数据：

| 列名 | 必填 | 说明 |
|------|------|------|
| 件号 | ✅ 是 | 主查询键 |
| 品名中文 | 否 | 辅助查询 |
| 品名外文 | 否 | 辅助查询 |
| 客户名称 | 否 | 询价客户 |
| 供应商名称 | ✅ 是 | 报价供应商 |
| 供应商报价 | ✅ 是 | 人民币 |
| 我的报价 | 否 | 人民币或美金 |
| 原厂副厂 | 否 | 原厂/副厂 |
| 报价日期 | 否 | 格式：YYYY-MM-DD |
| 来源订单 | 否 | Excel文件名 |

### 导入合并逻辑

- 相同件号 + 相同供应商 + 相同价格 → 跳过
- 相同件号 + 相同供应商 + 不同价格 → 追加历史记录
- 相同件号 + 不同供应商 → 追加新记录

## 打包发布

### 本地打包

```bash
# 安装PyInstaller
pip install pyinstaller

# 打包
pyinstaller build.spec
```

打包后的程序在 `dist/QuotationDB/` 目录下。

### GitHub Actions 自动构建（推荐）

本项目配置了 GitHub Actions，支持自动构建 Windows 和 macOS 版本。

**触发方式：**

1. **推送 Tag**（推荐）
   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```
   构建完成后会在 Releases 页面生成发布包。

2. **手动触发**
   - 进入 GitHub 仓库 → Actions → Build Release
   - 点击 "Run workflow"

**下载地址：**
构建完成后在 [Releases](../../releases) 页面下载。

## 项目结构

```
quotation_db/
├── src/
│   ├── main.py                 # 程序入口
│   ├── database/
│   │   ├── models.py           # 数据模型
│   │   └── db_manager.py       # 数据库操作
│   ├── gui/
│   │   ├── main_window.py      # 主窗口
│   │   └── styles.py           # 样式配置
│   ├── services/
│   │   ├── quotation_service.py # 报价业务逻辑
│   │   ├── excel_service.py     # Excel导入导出
│   │   └── merge_service.py     # 导入合并逻辑
│   └── utils/
│       └── config.py           # 配置文件
├── data/
│   └── quotations.db           # SQLite数据库文件
├── .github/
│   └── workflows/
│       └── build.yml           # GitHub Actions配置
├── requirements.txt
├── build.spec                  # PyInstaller配置
└── README.md
```

## 数据备份

数据库文件位于 `data/quotations.db`，可以直接复制该文件进行备份。

也可以通过软件的"导出Excel"功能导出数据进行备份。