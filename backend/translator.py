import os
import re
import xml.etree.ElementTree as ET
import zipfile

import argostranslate.package
import ctranslate2


_PACKAGE_READY = False
_PACKAGE = None
_TRANSLATOR = None


def _split_sentences(text: str):
    parts = re.split(r"([。！？!?；;\n])", text)
    sentences = []
    i = 0
    while i < len(parts):
        current = parts[i]
        if i + 1 < len(parts) and parts[i + 1] in "。！？!?；;\n":
            current += parts[i + 1]
            i += 2
        else:
            i += 1
        if current:
            sentences.append(current)
    return sentences


def _load_local_package(from_code: str, to_code: str):
    global _PACKAGE

    installed = argostranslate.package.get_installed_packages()
    candidate = next(
        (
            pkg
            for pkg in installed
            if pkg.type == "translate" and pkg.from_code == from_code and pkg.to_code == to_code
        ),
        None,
    )
    if candidate is None:
        return None

    _PACKAGE = candidate
    return candidate


def _ensure_translator_loaded():
    global _TRANSLATOR
    if _TRANSLATOR is None:
        model_path = str(_PACKAGE.package_path / "model")
        _TRANSLATOR = ctranslate2.Translator(model_path, device="cpu")


def prepare_language(from_code: str = "zh", to_code: str = "en"):
    """Ensure local Argos model package exists for zh->en."""
    global _PACKAGE_READY

    if from_code != "zh" or to_code != "en":
        raise ValueError("This MVP currently supports zh->en only")

    if _PACKAGE_READY:
        return

    pkg = _load_local_package(from_code, to_code)
    if pkg is None:
        # First-time setup only: requires network once to download model package.
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        target = next(
            (
                p
                for p in available
                if p.type == "translate" and p.from_code == from_code and p.to_code == to_code
            ),
            None,
        )
        if target is None:
            raise RuntimeError(f"No Argos package available for {from_code}->{to_code}")

        download_path = target.download()
        argostranslate.package.install_from_path(download_path)
        pkg = _load_local_package(from_code, to_code)

    if pkg is None:
        raise RuntimeError("Failed to load local Argos package after installation")

    _ensure_translator_loaded()
    _PACKAGE_READY = True


def translate_plain_text(text: str, from_code: str = "zh", to_code: str = "en") -> str:
    if not text or not text.strip():
        return text
    if from_code != "zh" or to_code != "en":
        raise ValueError("This MVP currently supports zh->en only")

    prepare_language(from_code, to_code)

    sentences = _split_sentences(text)
    tokenized = [_PACKAGE.tokenizer.encode(s) for s in sentences]

    target_prefix = None
    if getattr(_PACKAGE, "target_prefix", ""):
        target_prefix = [[_PACKAGE.target_prefix]] * len(tokenized)

    translated_batches = _TRANSLATOR.translate_batch(
        tokenized,
        target_prefix=target_prefix,
        replace_unknowns=True,
        max_batch_size=32,
        beam_size=4,
        num_hypotheses=1,
        length_penalty=0.2,
        return_scores=False,
    )

    translated_chunks = []
    for batch in translated_batches:
        tokens = batch.hypotheses[0]
        value = _PACKAGE.tokenizer.decode(tokens)

        if getattr(_PACKAGE, "target_prefix", "") and value.startswith(_PACKAGE.target_prefix):
            value = value[len(_PACKAGE.target_prefix):]

        if value.startswith(" "):
            value = value[1:]

        translated_chunks.append(value)

    return "".join(translated_chunks)


def _bilingual_block(original: str, translated: str) -> str:
    if not original.strip():
        return original
    return f"{original}\nEN: {translated}"


def _bilingual_with_prefix(prefix: str, original: str, translated: str) -> str:
    if not original.strip():
        return prefix + original
    return f"{prefix}{original}\n{prefix}EN: {translated}"


def safe_translate_markdown_line(line: str, from_code: str = "zh", to_code: str = "en") -> str:
    """Translate markdown-readable text while preserving structure tokens."""
    strip_text = line.strip()
    if not strip_text:
        return line

    has_newline = line.endswith("\n")
    raw = line[:-1] if has_newline else line

    def seg(text: str) -> str:
        return translate_plain_text(text, from_code, to_code)

    if strip_text.startswith("```"):
        return line

    if re.fullmatch(r"\|?\s*:?[-]+:?(\s*\|\s*:?[-]+:?)*\s*\|?", strip_text):
        return line

    m = re.match(r"^(\s*#{1,6}\s+)(.*)$", raw)
    if m:
        original = m.group(2)
        translated = seg(original)
        out = _bilingual_with_prefix(m.group(1), original, translated)
        return out + ("\n" if has_newline else "")

    m = re.match(r"^(\s*(?:[-*+]\s+|\d+\.\s+))(.*)$", raw)
    if m:
        original = m.group(2)
        translated = seg(original)
        out = _bilingual_with_prefix(m.group(1), original, translated)
        return out + ("\n" if has_newline else "")

    m = re.match(r"^(\s*>\s+)(.*)$", raw)
    if m:
        original = m.group(2)
        translated = seg(original)
        out = _bilingual_with_prefix(m.group(1), original, translated)
        return out + ("\n" if has_newline else "")

    if raw.lstrip().startswith("|") and "|" in raw:
        cells = raw.split("|")
        for idx in range(1, len(cells) - 1):
            cell_raw = cells[idx]
            cell_core = cell_raw.strip()
            if not cell_core:
                continue
            translated = seg(cell_core)
            leading = cell_raw[: len(cell_raw) - len(cell_raw.lstrip())]
            trailing = cell_raw[len(cell_raw.rstrip()) :]
            cells[idx] = f"{leading}{cell_core}<br>EN: {translated}{trailing}"
        out = "|".join(cells)
        return out + ("\n" if has_newline else "")

    out = _bilingual_block(raw, seg(raw))
    return out + ("\n" if has_newline else "")


def translate_markdown_file(input_file: str, output_file: str, from_code: str = "zh", to_code: str = "en"):
    with open(input_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    translated_lines = [safe_translate_markdown_line(line, from_code, to_code) for line in lines]

    with open(output_file, "w", encoding="utf-8") as f:
        f.writelines(translated_lines)


def translate_docx_file(input_file: str, output_file: str, from_code: str = "zh", to_code: str = "en"):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    xml_space = "{http://www.w3.org/XML/1998/namespace}space"
    ET.register_namespace("w", ns["w"])

    def paragraph_text(paragraph: ET.Element) -> str:
        parts = []
        for node in paragraph.findall(".//w:t", ns):
            if node.text:
                parts.append(node.text)
        return "".join(parts)

    def append_translation_line(paragraph: ET.Element, translated: str):
        source_runs = paragraph.findall("w:r", ns)
        target_run = ET.SubElement(paragraph, f"{{{ns['w']}}}r")

        # Reuse the first run style so translated line keeps visual consistency.
        for run in source_runs:
            run_prop = run.find("w:rPr", ns)
            if run_prop is not None:
                target_run.append(ET.fromstring(ET.tostring(run_prop, encoding="unicode")))
                break

        ET.SubElement(target_run, f"{{{ns['w']}}}br")
        text_node = ET.SubElement(target_run, f"{{{ns['w']}}}t")
        text_node.text = translated
        if translated.startswith(" ") or translated.endswith(" "):
            text_node.set(xml_space, "preserve")

    def process_xml_bytes(xml_bytes: bytes) -> bytes:
        root = ET.fromstring(xml_bytes)
        paragraphs = list(root.findall(".//w:p", ns))
        for paragraph in paragraphs:
            original = paragraph_text(paragraph)
            if not original.strip():
                continue
            translated = translate_plain_text(original, from_code, to_code)
            append_translation_line(paragraph, translated)

        return ET.tostring(root, encoding="utf-8", xml_declaration=True)

    with zipfile.ZipFile(input_file, "r") as zin, zipfile.ZipFile(output_file, "w") as zout:
        xml_candidates = {
            name
            for name in zin.namelist()
            if re.fullmatch(r"word/(document|header\d+|footer\d+)\.xml", name)
        }

        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in xml_candidates:
                data = process_xml_bytes(data)
            zout.writestr(item, data)


def translate_file(input_file: str, output_file: str, from_code: str = "zh", to_code: str = "en"):
    ext = os.path.splitext(input_file)[1].lower()
    out_ext = os.path.splitext(output_file)[1].lower()

    if ext not in {".md", ".docx"}:
        raise ValueError("Only .md and .docx are supported")
    if ext != out_ext:
        raise ValueError("Output extension must match input extension")

    prepare_language(from_code, to_code)

    if ext == ".md":
        translate_markdown_file(input_file, output_file, from_code, to_code)
    else:
        translate_docx_file(input_file, output_file, from_code, to_code)
