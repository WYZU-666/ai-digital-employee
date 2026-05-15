"""
文档生成模块 - PPT / Word 文档生成
功能：根据用户主题和内容，自动生成专业格式的 PPT 和 Word 文档
"""

import os
import re
from datetime import datetime
from typing import Optional

# ==================== PPT 生成 ====================

def generate_ppt(title: str, content: str, output_dir: str = "output") -> dict:
    """
    根据主题和内容生成PPT文件
    title: PPT标题
    content: 详细内容描述（可以是结构化的文本或要点列表）
    返回: {"success": True/False, "file_path": "...", "message": "..."}
    """
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.enum.shapes import MSO_SHAPE

    try:
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

        # 创建演示文稿（16:9）
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        # 定义配色方案 - 艾威航空科技风格
        COLORS = {
            "primary": RGBColor(0, 82, 155),      # 深蓝 #00529B
            "secondary": RGBColor(0, 120, 200),    # 亮蓝 #0078C8
            "accent": RGBColor(255, 140, 0),       # 橙色 #FF8C00
            "dark": RGBColor(33, 37, 41),          # 深色文字 #212529
            "light": RGBColor(248, 249, 250),      # 浅背景 #F8F9FA
            "white": RGBColor(255, 255, 255),
        }

        # 解析内容为幻灯片列表
        slides_data = parse_content_for_slides(title, content)

        for idx, slide_info in enumerate(slides_data):
            slide = prs.slides.add_slide(prs.slide_layouts[6])  # 空白布局
            s_type = slide_info.get("type", "content")
            s_title = slide_info.get("title", "")
            s_content = slide_info.get("content", "")

            if s_type == "cover":
                _create_cover_slide(slide, title, COLORS)
            elif s_type == "toc":
                _create_toc_slide(slide, s_content, COLORS)
            else:
                _create_content_slide(slide, s_title, s_content, idx + 1, len(slides_data), COLORS)

        # 保存文件
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        safe_title = re.sub(r'[\\/:*?"<>|]', '', title)[:30]
        filename = f"{safe_title}_{timestamp}.pptx"
        filepath = os.path.join(output_dir, filename)
        prs.save(filepath)

        return {
            "success": True,
            "file_path": filepath,
            "filename": filename,
            "slide_count": len(slides_data),
            "message": f"成功生成 {len(slides_data)} 页 PPT：{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "file_path": None,
            "message": f"PPT 生成失败：{str(e)}"
        }


def parse_content_for_slides(title: str, content: str) -> list:
    """
    将内容解析为幻灯片数据结构
    支持格式：
    - 自动分段解析
    - 用 ## 表示章节标题
    - 用 - 或数字. 表示要点
    """
    slides = []

    # 第1页：封面
    slides.append({"type": "cover", "title": title, "content": ""})

    # 解析正文内容
    lines = content.strip().split('\n')
    current_section = ""
    section_points = []

    def flush_section():
        nonlocal current_section, section_points
        if current_section and section_points:
            slides.append({
                "type": "content",
                "title": current_section,
                "content": "\n".join(section_points)
            })
        section_points = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 检测章节标题
        if line.startswith('##') or (len(line) < 30 and not line.startswith('-') and not line[0].isdigit()):
            flush_section()
            current_section = line.lstrip('#').strip()
        else:
            # 要点内容
            clean_line = re.sub(r'^[-*•]\s*', '', line).lstrip('0123456789.). ')
            if clean_line:
                section_points.append(clean_line)

    # 最后一个章节
    flush_section()

    # 如果没有解析出有效章节，把全部内容放一页
    if len(slides) <= 1:
        points = [re.sub(r'^[-*•]\s*', '', l).lstrip('0123456789.). ') for l in lines if l.strip()]
        if points:
            slides.append({
                "type": "content",
                "title": "主要内容",
                "content": "\n".join(points[:10])  # 最多10条
            })

    return slides


def _create_cover_slide(slide, title: str, colors: dict):
    """创建封面页"""
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.enum.shapes import MSO_SHAPE

    # 背景
    background = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0), Inches(0), Inches(13.333), Inches(7.5)
    )
    background.fill.solid()
    background.fill.fore_color.rgb = colors["primary"]
    background.line.fill.background()

    # 装饰条
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0), Inches(4.8), Inches(13.333), Inches(0.08)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = colors["accent"]
    bar.line.fill.background()

    # 主标题
    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.7), Inches(1.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(44)
    p.font.bold = True
    p.font.color.rgb = colors["white"]
    p.alignment = PP_ALIGN.CENTER

    # 副标题
    sub_box = slide.shapes.add_textbox(Inches(0.8), Inches(3.8), Inches(11.7), Inches(0.6))
    stf = sub_box.text_frame
    sp = stf.paragraphs[0]
    sp.text = "广州艾威航空科技股份有限公司"
    sp.font.size = Pt(18)
    sp.font.color.rgb = RGBColor(200, 220, 240)
    sp.alignment = PP_ALIGN.CENTER

    # 日期
    date_box = slide.shapes.add_textbox(Inches(0.8), Inches(5.2), Inches(11.7), Inches(0.5))
    dtf = date_box.text_frame
    dp = dtf.paragraphs[0]
    dp.text = datetime.now().strftime("%Y年%m月%d")
    dp.font.size = Pt(14)
    dp.font.color.rgb = RGBColor(180, 200, 220)
    dp.alignment = PP_ALIGN.CENTER


def _create_toc_slide(slide, content: str, colors: dict):
    """创建目录页"""
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.enum.shapes import MSO_SHAPE

    # 标题
    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11.7), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "目 录"
    p.font.size = Pt(32)
    p.font.bold = True
    p.font.color.rgb = colors["primary"]

    # 目录项
    items = content.split('\n')[:8]  # 最多8项
    start_y = 1.6
    for i, item in enumerate(items):
        item = item.strip()
        if not item:
            continue

        y_pos = start_y + i * 0.65

        # 编号圆圈
        circle = slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            Inches(1.0), Inches(y_pos), Inches(0.4), Inches(0.4)
        )
        circle.fill.solid()
        circle.fill.fore_color.rgb = colors["secondary"]
        circle.line.fill.background()

        # 编号文字
        num_box = slide.shapes.add_textbox(Inches(1.0), Inches(y_pos), Inches(0.4), Inches(0.4))
        ntf = num_box.text_frame
        np = ntf.paragraphs[0]
        np.text = str(i + 1)
        np.font.size = Pt(14)
        np.font.bold = True
        np.font.color.rgb = colors["white"]
        np.alignment = PP_ALIGN.CENTER

        # 标题文字
        text_box = slide.shapes.add_textbox(Inches(1.6), Inches(y_pos + 0.05), Inches(10), Inches(0.4))
        ttf = text_box.text_frame
        tp = ttf.paragraphs[0]
        tp.text = item
        tp.font.size = Pt(18)
        tp.font.color.rgb = colors["dark"]


def _create_content_slide(slide, title: str, content: str, page_num: int, total_pages: int, colors: dict):
    """创建内容页"""
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.enum.shapes import MSO_SHAPE

    # 顶部装饰线
    top_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0), Inches(0), Inches(13.333), Inches(0.06)
    )
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = colors["primary"]
    top_bar.line.fill.background()

    # 左侧色块
    left_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0), Inches(0), Inches(0.12), Inches(7.5)
    )
    left_bar.fill.solid()
    left_bar.fill.fore_color.rgb = colors["secondary"]
    left_bar.line.fill.background()

    # 标题
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = colors["primary"]

    # 分隔线
    sep = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0.6), Inches(1.15), Inches(12), Inches(0.02)
    )
    sep.fill.solid()
    sep.fill.fore_color.rgb = colors["accent"]
    sep.line.fill.background()

    # 内容区域
    content_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11.8), Inches(5.5))
    ctf = content_box.text_frame
    ctf.word_wrap = True

    lines = content.split('\n')
    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        if i == 0:
            cp = ctf.paragraphs[0]
        else:
            cp = ctf.add_paragraph()

        cp.text = "▸ " + line
        cp.font.size = Pt(18)
        cp.font.color.rgb = colors["dark"]
        cp.space_after = Pt(10)

    # 页码
    pg_box = slide.shapes.add_textbox(Inches(12.3), Inches(7.0), Inches(0.8), Inches(0.35))
    pgf = pg_box.text_frame
    pgp = pgf.paragraphs[0]
    pgp.text = str(page_num)
    pgp.font.size = Pt(12)
    pgp.font.color.rgb = RGBColor(150, 160, 170)
    pgp.alignment = PP_ALIGN.RIGHT


# ==================== Word 生成 ====================

def generate_docx(title: str, content: str, output_dir: str = "output") -> dict:
    """
    根据主题和内容生成Word文档
    title: 文档标题
    content: 详细内容
    返回: {"success": True/False, "file_path": "...", "message": "..."}
    """
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn

    try:
        os.makedirs(output_dir, exist_ok=True)

        doc = Document()

        # 设置默认字体
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Microsoft YaHei'
        font.size = Pt(12)
        element = style.element
        rpr = element.find(qn('w:rPr'))
        if rpr is not None:
            rFonts = rpr.find(qn('w:rFonts'))
            if rFonts is not None:
                rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

        # ===== 封面 =====
        # 公司名
        company_p = doc.add_paragraph()
        company_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = company_p.add_run("广州艾威航空科技股份有限公司")
        run.font.size = Pt(16)
        run.font.color.rgb = RGBColor(0, 82, 155)
        run.font.name = 'Microsoft YaHei'

        # 空行
        for _ in range(3):
            doc.add_paragraph()

        # 标题
        title_p = doc.add_paragraph()
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title_p.add_run(title)
        run.font.size = Pt(26)
        run.font.bold = True
        run.font.color.rgb = RGBColor(33, 37, 41)
        run.font.name = 'Microsoft YaHei'

        # 空行
        for _ in range(2):
            doc.add_paragraph()

        # 日期
        date_p = doc.add_paragraph()
        date_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = date_p.add_run(datetime.now().strftime("%Y年%m月%d"))
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(128, 128, 128)

        # 分页
        doc.add_page_break()

        # ===== 正文 =====
        sections = parse_content_for_docx(content)

        for sec in sections:
            sec_title = sec.get("title", "")
            sec_body = sec.get("content", "")
            sec_type = sec.get("type", "normal")

            if sec_type == "heading":
                h = doc.add_heading(sec_title, level=1)
                for run in h.runs:
                    run.font.color.rgb = RGBColor(0, 82, 155)

            elif sec_type == "subheading":
                h = doc.add_heading(sec_title, level=2)
                for run in h.runs:
                    run.font.color.rgb = RGBColor(0, 120, 200)

            else:
                if sec_title:
                    h = doc.add_heading(sec_title, level=2)
                    for run in h.runs:
                        run.font.color.rgb = RGBColor(0, 120, 200)

                # 内容段落
                paragraphs = sec_body.split('\n')
                for para_text in paragraphs:
                    para_text = para_text.strip()
                    if not para_text:
                        continue
                    p = doc.add_paragraph()
                    # 处理要点符号
                    if para_text.startswith('-') or para_text.startswith('*'):
                        clean = re.sub(r'^[-*]\s*', '', para_text).strip()
                        run = p.add_run(f"● {clean}")
                        p.paragraph_format.left_indent = Cm(0.5)
                        run.font.size = Pt(12)
                    else:
                        run = p.add_run(para_text)
                        run.font.size = Pt(12)

        # 保存
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        safe_title = re.sub(r'[\\/:*?"<>|]', '', title)[:30]
        filename = f"{safe_title}_{timestamp}.docx"
        filepath = os.path.join(output_dir, filename)
        doc.save(filepath)

        return {
            "success": True,
            "file_path": filepath,
            "filename": filename,
            "message": f"成功生成 Word 文档：{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "file_path": None,
            "message": f"Word 文档生成失败：{str(e)}"
        }


def parse_content_for_docx(content: str) -> list:
    """将内容解析为文档结构"""
    sections = []
    lines = content.strip().split('\n')

    current_title = ""
    current_body = []
    heading_level = 0  # 0=body, 1=h1, 2=h2

    def flush():
        nonlocal current_title, current_body, heading_level
        if current_body or current_title:
            sec_type = "heading" if heading_level == 1 else ("subheading" if heading_level == 2 else "normal")
            sections.append({
                "type": sec_type,
                "title": current_title,
                "content": "\n".join(current_body)
            })
        current_body = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # 检测标题级别
        if stripped.startswith('##'):
            flush()
            current_title = stripped.lstrip('#').strip()
            heading_level = 2
        elif stripped.startswith('#'):
            flush()
            current_title = stripped.lstrip('#').strip()
            heading_level = 1
        elif len(stripped) < 40 and not stripped.startswith('-') and not stripped.startswith('*') and not stripped[0].isdigit() and not any(c in stripped for c in '。，！？;'):
            # 可能是短标题行
            if current_body:
                flush()
            current_title = stripped
            heading_level = 2
        else:
            clean = re.sub(r'^[-*•]\s*', '', stripped).lstrip('0123456789.). ').strip()
            if clean:
                current_body.append(clean)
                heading_level = max(heading_level, 0)

    flush()

    # 如果没有解析出任何结构，整体作为普通内容
    if not sections:
        body_lines = [re.sub(r'^[-*]\s*', '', l).lstrip('0123456789.). ').strip() for l in lines if l.strip()]
        if body_lines:
            sections.append({
                "type": "normal",
                "title": "",
                "content": "\n".join(body_lines)
            })

    return sections
