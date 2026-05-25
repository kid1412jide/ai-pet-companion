"""生成项目简介 Word 文档"""

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

doc = Document()

for section in doc.sections:
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(3)
    section.right_margin = Cm(3)

style = doc.styles["Normal"]
style.font.name = "微软雅黑"
style.font.size = Pt(12)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
style.paragraph_format.line_spacing = 1.5

# 标题
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run("AI 萌宠伴侣")
run.font.size = Pt(24)
run.font.bold = True
run.font.name = "微软雅黑"
run.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

doc.add_paragraph()

# 功能简介
h = doc.add_heading("功能简介", level=1)
for r in h.runs:
    r.font.name = "微软雅黑"
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

p = doc.add_paragraph()
p.paragraph_format.first_line_indent = Cm(0.74)
p.add_run(
    "「AI 萌宠伴侣」是一款基于 Python tkinter 开发的桌面智能宠物应用。"
    "用户可以在电脑上养一只 Canvas 手绘的卡通猫咪，通过文字对话与它互动。"
    "宠物拥有心情、饥饿、精力、好感度四项属性，会随时间和互动实时变化，"
    "并驱动表情和动画做出响应。应用接入 Ollama 本地大模型（gemma4:e4b），"
    "AI 能感知宠物的实时状态，给出符合实情的智能回复。"
    "同时涵盖文件文本/二进制读写、seek/tell 文件定位、OS 目录管理等实验要求。"
)

# 大纲
h = doc.add_heading("功能大纲", level=1)
for r in h.runs:
    r.font.name = "微软雅黑"
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

outline = [
    "Canvas 手绘卡通猫咪，表情随心情自动切换，含眨眼、摆尾、弹跳动画",
    "心情/饥饿/精力/好感度四维属性系统，支持喂食、玩耍、休息互动",
    "接入 Ollama gemma4:e4b 本地大模型，AI 感知宠物实时状态进行智能对话",
    "对话历史以文本文件保存，宠物状态以二进制文件（pickle）保存",
    "seek() / tell() 定位修改文件中指定数据",
    "D 盘自动创建存档目录，支持文件列举、删除等 OS 操作",
    "自定义圆角按钮、进度条、聊天气泡等精美 UI 组件",
]

for item in outline:
    doc.add_paragraph(item, style="List Bullet")

# 保存
path = "E:/PythonCode/ai_pet_companion/AI萌宠伴侣_简介.docx"
doc.save(path)
print(f"OK: {path}")
