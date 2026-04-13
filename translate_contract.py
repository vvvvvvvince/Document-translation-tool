import argostranslate.package
import argostranslate.translate
import os
import re

# --- 配置区 ---
INPUT_FILE = "demo1.docx"    # 支持 .md / .docx
OUTPUT_FILE = "contract_en1.docx"  # 输出文件名需与输入类型匹配


def translate_plain_text(text: str) -> str:
    """翻译普通文本。空白内容直接返回。"""
    if not text or not text.strip():
        return text
    return argostranslate.translate.translate(text, "zh", "en")

def prepare_language():
    """下载并安装中转英模型（仅需运行一次）"""
    print("[*] 正在检查语言包...")
    argostranslate.package.update_package_index()
    available_packages = argostranslate.package.get_available_packages()
    package_to_install = next(
        filter(lambda x: x.from_code == "zh" and x.to_code == "en", available_packages)
    )
    if not any(
        pkg.from_code == "zh" and pkg.to_code == "en"
        for pkg in argostranslate.package.get_installed_packages()
    ):
        print(f"[*] 正在下载语言包 (可能需要几分钟)...")
        argostranslate.package.install_from_path(package_to_install.download())
        print("[+] 语言包安装成功！")
    else:
        print("[+] 语言包已就绪。")

def safe_translate(text):
    """在保留 Markdown 结构的前提下翻译可读文本。"""
    strip_text = text.strip()
    if not strip_text:
        return text

    # 保留换行符，避免翻译后行结构错位。
    has_newline = text.endswith("\n")
    raw = text[:-1] if has_newline else text

    def _translate_segment(segment: str) -> str:
        return translate_plain_text(segment)

    # 代码块分隔符不翻译。
    if strip_text.startswith("```"):
        return text

    # 表格分隔行不翻译，如 | :--- | :--- |
    if re.fullmatch(r"\|?\s*:?[-]+:?(\s*\|\s*:?[-]+:?)*\s*\|?", strip_text):
        return text

    # 标题：仅翻译 # 后面的内容
    m = re.match(r"^(\s*#{1,6}\s+)(.*)$", raw)
    if m:
        out = m.group(1) + _translate_segment(m.group(2))
        return out + ("\n" if has_newline else "")

    # 列表（无序/有序）：仅翻译列表项正文
    m = re.match(r"^(\s*(?:[-*+]\s+|\d+\.\s+))(.*)$", raw)
    if m:
        out = m.group(1) + _translate_segment(m.group(2))
        return out + ("\n" if has_newline else "")

    # 引用：仅翻译 > 后面的内容
    m = re.match(r"^(\s*>\s+)(.*)$", raw)
    if m:
        out = m.group(1) + _translate_segment(m.group(2))
        return out + ("\n" if has_newline else "")

    # 表格内容行：翻译每个单元格文本，保留 | 结构。
    if raw.lstrip().startswith("|") and "|" in raw:
        cells = raw.split("|")
        for i in range(1, len(cells) - 1):
            cells[i] = _translate_segment(cells[i])
        out = "|".join(cells)
        return out + ("\n" if has_newline else "")

    out = _translate_segment(raw)
    return out + ("\n" if has_newline else "")


def translate_markdown_file(input_file: str, output_file: str):
    with open(input_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    translated_lines = [safe_translate(line) for line in lines]

    with open(output_file, "w", encoding="utf-8") as f:
        f.writelines(translated_lines)


def translate_docx_file(input_file: str, output_file: str):
    try:
        from docx import Document
    except ImportError:
        print("[!] 未检测到 python-docx，请先安装：")
        print("    pip install python-docx")
        return False

    doc = Document(input_file)

    for paragraph in doc.paragraphs:
        paragraph.text = translate_plain_text(paragraph.text)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.text = translate_plain_text(paragraph.text)

    doc.save(output_file)
    return True

def main():
    if not os.path.exists(INPUT_FILE):
        print(f"[!] 找不到文件: {INPUT_FILE}")
        return

    input_ext = os.path.splitext(INPUT_FILE)[1].lower()
    output_ext = os.path.splitext(OUTPUT_FILE)[1].lower()
    if input_ext not in {".md", ".docx"}:
        print(f"[!] 暂不支持该输入格式: {input_ext}（仅支持 .md / .docx）")
        return
    if output_ext != input_ext:
        print(f"[!] 输出格式需与输入一致。当前输入 {input_ext}，输出 {output_ext}")
        return

    prepare_language()

    print(f"[*] 开始翻译 {INPUT_FILE}...")
    if input_ext == ".md":
        translate_markdown_file(INPUT_FILE, OUTPUT_FILE)
    else:
        ok = translate_docx_file(INPUT_FILE, OUTPUT_FILE)
        if not ok:
            return

    print(f"[+] 翻译完成！结果已保存至: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()