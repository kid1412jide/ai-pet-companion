"""OS 扩展操作模块"""

import os
import shutil
from datetime import datetime


class OSOperations:
    """OS 文件系统操作"""

    SAVE_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saves")

    @classmethod
    def create_save_dir(cls):
        """创建存档目录结构"""
        today = datetime.now().strftime("%Y-%m-%d")
        day_dir = os.path.join(cls.SAVE_ROOT, today)
        os.makedirs(day_dir, exist_ok=True)
        return day_dir

    @classmethod
    def list_save_files(cls, date=None):
        """列出存档文件"""
        if date:
            target_dir = os.path.join(cls.SAVE_ROOT, date)
        else:
            target_dir = cls.SAVE_ROOT

        if not os.path.exists(target_dir):
            return []

        result = []
        if date:
            # 列出指定日期目录下的文件
            for f in os.listdir(target_dir):
                full_path = os.path.join(target_dir, f)
                if os.path.isfile(full_path):
                    size = os.path.getsize(full_path)
                    result.append((f, size, full_path))
        else:
            # 列出所有日期目录
            for d in os.listdir(target_dir):
                day_dir = os.path.join(target_dir, d)
                if os.path.isdir(day_dir):
                    for f in os.listdir(day_dir):
                        full_path = os.path.join(day_dir, f)
                        if os.path.isfile(full_path):
                            size = os.path.getsize(full_path)
                            result.append((f"{d}/{f}", size, full_path))
        return result

    @classmethod
    def delete_save(cls, filepath):
        """删除指定存档（仅限 SAVE_ROOT 目录内）"""
        real_path = os.path.realpath(filepath)
        real_root = os.path.realpath(cls.SAVE_ROOT)
        if not real_path.startswith(real_root + os.sep):
            raise ValueError(f"路径不在存档目录内: {filepath}")
        if os.path.exists(real_path):
            os.remove(real_path)
            return True
        return False

    @classmethod
    def get_save_path(cls, filename="pet_state.dat"):
        """获取当前存档路径"""
        day_dir = cls.create_save_dir()
        return os.path.join(day_dir, filename)

    @classmethod
    def get_save_info(cls):
        """获取存档目录信息"""
        if not os.path.exists(cls.SAVE_ROOT):
            return {"exists": False, "count": 0, "total_size": 0}

        file_count = 0
        total_size = 0
        for root, dirs, files in os.walk(cls.SAVE_ROOT):
            for f in files:
                fp = os.path.join(root, f)
                file_count += 1
                total_size += os.path.getsize(fp)

        return {
            "exists": True,
            "count": file_count,
            "total_size": total_size,
            "root": cls.SAVE_ROOT,
        }

    @classmethod
    def create_number_file_for_experiment(cls):
        """实验要求：在D盘建文件夹，构造含10个整数的文本文件"""
        from file_manager import FileManager
        cls.create_save_dir()
        filepath = cls.get_save_path("numbers.txt")
        numbers = FileManager.create_number_file(filepath, 10)
        return filepath, numbers
