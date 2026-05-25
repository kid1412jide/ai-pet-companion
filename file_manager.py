"""文件操作模块 — 文本/二进制读写 + seek/tell"""

import pickle
import os
from datetime import datetime


class FileManager:
    """文件读写管理"""

    @staticmethod
    def save_chat_history_txt(history, filepath):
        """将对话历史写入文本文件"""
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("=" * 50 + "\n")
            f.write("  AI 萌宠伴侣 对话历史\n")
            f.write(f"  存档时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 50 + "\n\n")
            for time_str, role, content in history:
                f.write(f"[{time_str}] {role}: {content}\n")
        return filepath

    @staticmethod
    def load_chat_history_txt(filepath):
        """从文本文件读取对话历史"""
        history = []
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("[") and "] " in line:
                    bracket_end = line.index("] ")
                    time_str = line[1:bracket_end]
                    rest = line[bracket_end + 2:]
                    if ": " in rest:
                        colon_idx = rest.index(": ")
                        role = rest[:colon_idx]
                        content = rest[colon_idx + 2:]
                        history.append((time_str, role, content))
        return history

    @staticmethod
    def save_pet_state_bin(state, filepath):
        """用 pickle 将宠物状态保存为二进制文件"""
        with open(filepath, "wb") as f:
            pickle.dump(state.to_dict(), f)
        return filepath

    @staticmethod
    def load_pet_state_bin(filepath):
        """从二进制文件加载宠物状态"""
        from pet_state import PetState
        with open(filepath, "rb") as f:
            data = pickle.load(f)
        return PetState.from_dict(data)

    @staticmethod
    def modify_chat_record(filepath, record_index, new_content):
        """用 seek/tell 修改文本文件中第 record_index 条对话记录（0-indexed）

        返回 (修改前内容, 修改后内容, tell位置)
        """
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # 找到数据行（跳过头部）
        data_lines = []
        header_lines = []
        in_data = False
        for i, line in enumerate(lines):
            if line.strip().startswith("[") and "] " in line:
                in_data = True
            if in_data:
                data_lines.append(i)
            else:
                header_lines.append(i)

        if record_index < 0 or record_index >= len(data_lines):
            return None, None, -1

        target_line_idx = data_lines[record_index]
        old_line = lines[target_line_idx].rstrip("\n")

        # 提取时间戳和角色，保持格式一致
        bracket_end = old_line.index("] ")
        time_and_role = old_line[:bracket_end + 2]  # "[HH:MM:SS] 角色: "
        new_line = time_and_role + new_content + "\n"
        lines[target_line_idx] = new_line

        # 用 seek/tell 方式重写文件
        with open(filepath, "r+", encoding="utf-8") as f:
            # 先用 tell 记录各行位置
            positions = []
            for line in lines:
                positions.append(f.tell())
                f.readline()

            # seek 到目标行位置
            f.seek(positions[target_line_idx])
            # 先读取后续行的内容（防止 write 覆盖它们）
            remaining = f.read()

            # 重新 seek 并写入新行 + 后续行
            f.seek(positions[target_line_idx])
            f.write(new_line)
            tell_pos = f.tell()
            f.write(remaining)
            f.truncate()  # 截断旧数据残留

        return old_line, new_line.rstrip("\n"), tell_pos

    # ========== 实验要求的辅助方法 ==========

    @staticmethod
    def save_mixed_data(filepath_txt, filepath_bin):
        """构造含 int/float/bool/str 的 list，分别以文本和二进制写入"""
        data = [42, 3.14, True, "Hello Python"]

        # 文本文件写入
        with open(filepath_txt, "w", encoding="utf-8") as f:
            for item in data:
                f.write(f"{item}\n")

        # 二进制文件写入
        with open(filepath_bin, "wb") as f:
            pickle.dump(data, f)

        return data

    @staticmethod
    def load_and_verify(filepath_txt, filepath_bin):
        """读取并验证两种格式的文件"""
        # 文本文件读取
        with open(filepath_txt, "r", encoding="utf-8") as f:
            txt_lines = [line.strip() for line in f.readlines()]

        # 二进制文件读取
        with open(filepath_bin, "rb") as f:
            bin_data = pickle.load(f)

        return txt_lines, bin_data

    @staticmethod
    def create_number_file(filepath, count=10):
        """创建包含 count 个随机整数的文本文件，每行一个数字"""
        import random
        numbers = [random.randint(1, 100) for _ in range(count)]
        with open(filepath, "w", encoding="utf-8") as f:
            for num in numbers:
                f.write(f"{num}\n")
        return numbers

    @staticmethod
    def modify_numbers_by_seek(filepath, index, new_value):
        """用 seek/tell 修改文件中第 index 行的数字（0-indexed）"""
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()

        if index < 0 or index >= len(lines):
            return None, None, -1

        old_value = lines[index].strip()
        new_line = f"{new_value}\n"
        lines[index] = new_line

        with open(filepath, "r+", encoding="utf-8") as f:
            positions = []
            for line in lines:
                positions.append(f.tell())
                f.readline()
            f.seek(positions[index])
            remaining = f.read()
            f.seek(positions[index])
            f.write(new_line)
            tell_pos = f.tell()
            f.write(remaining)
            f.truncate()

        return old_value, str(new_value), tell_pos
