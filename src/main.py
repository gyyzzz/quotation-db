"""
程序入口
"""
import sys
import os

# 添加src目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.gui.main_window import run_app


def main():
    """主函数"""
    run_app()


if __name__ == "__main__":
    main()