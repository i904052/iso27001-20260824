# -*- coding: utf-8 -*-
"""
本機執行：把你的 ISO 27001 LA 題庫 PDF 轉成刷題 app 用的 questions.json。
用法：
    pip install pypdf
    python parse_pdf_to_json.py ISO-IEC-27001-Lead-Auditor-CN_V15_65.pdf
輸出 questions.json，放到與 iso27001_quiz.html 同目錄即可自動載入。
"""
import re, sys, json

MARKER = re.compile(r"([A-Z])[\.\uFF0E]")
ANSWER = re.compile(r"\nAnswer:[ \t]*((?:[A-Z](?:[,\s]*[A-Z])*)+)")
CJK = r"\u4e00-\u9fff"
SPEAKER = re.compile(r"^(您|SM|SH|IT經理|問題)[：:]")
END_PUNCT = re.compile(r"[。！？!?]$")
COLON = re.compile(r"[：:]$")


def _join_two(a, b):
    if re.search(rf"[{CJK}]$", a) or re.search(rf"^[{CJK}]", b):
        if re.search(r"[A-Za-z0-9]$", a) and re.search(rf"^[{CJK}]", b):
            return a + " " + b
        return a + b
    if a[-1] in "%)]）」』、，;；" or b[0] in "([{（「『":
        return a + b
    if a[-1].isalnum() and b[0].isalnum():
        return a + " " + b
    return a + b


def reflow(text):
    """Join PDF line-wraps; keep dialogue / list breaks."""
    if not text:
        return text
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ""
    out = [lines[0]]
    for line in lines[1:]:
        prev = out[-1]
        if SPEAKER.match(line) or END_PUNCT.search(prev) or COLON.search(prev):
            out.append(line)
        else:
            out[-1] = _join_two(prev, line)
    return "\n".join(out)


def _candidates(body):
    """Letter+dot markers at line start or after whitespace (not mid-word)."""
    out = []
    for m in MARKER.finditer(body):
        i = m.start()
        if i > 0 and body[i - 1] not in "\n\r \t":
            continue
        out.append(m)
    return out


def _keep_sequential(cands, allow_gaps):
    kept = []
    expected = "A"
    for m in cands:
        letter = m.group(1)
        if letter == expected:
            kept.append(m)
            expected = chr(ord(expected) + 1)
            if expected > "Z":
                break
        elif allow_gaps and letter > expected and "A" <= letter <= "Z":
            # PDF 偶爾漏印 B.，仍切出 A、C…
            kept.append(m)
            expected = chr(ord(letter) + 1)
            if expected > "Z":
                break
    return kept


def split_opts(body):
    cands = _candidates(body)
    kept = _keep_sequential(cands, allow_gaps=False)
    if len(kept) < 2:
        kept = _keep_sequential(cands, allow_gaps=True)
    if len(kept) < 2:
        return None, {}
    q_text = body[: kept[0].start()].strip()
    opts = {}
    for j, m in enumerate(kept):
        end = kept[j + 1].start() if j + 1 < len(kept) else len(body)
        opts[m.group(1)] = body[m.end() : end].strip()
    return q_text, opts


def main(pdf_path):
    from pypdf import PdfReader
    reader = PdfReader(pdf_path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)

    lines = []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            continue
        if "IT Certification Guaranteed" in s:
            continue
        if s.isdigit() and len(s) <= 3:
            continue
        lines.append(line)
    text = "\n".join(lines)

    blocks = re.split(r"QUESTION NO:\s*(\d+)", text)
    bank = {}
    for i in range(1, len(blocks), 2):
        num = blocks[i]
        content = blocks[i + 1]

        m_ans = ANSWER.search(content)
        if not m_ans:
            continue
        body = content[: m_ans.start()]
        tail = content[m_ans.end() :]
        explain = ""
        m_exp = re.search(r"Explanation:\s*\n?", tail)
        if m_exp:
            explain = tail[m_exp.end() :].strip()[:1500]

        q_text, opts = split_opts(body)
        if not opts:
            continue
        bank[num] = {
            "q": reflow(q_text),
            "opts": {k: reflow(v) for k, v in opts.items()},
            "explain": reflow(explain),
        }

    out = "questions.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(bank, f, ensure_ascii=False)
    print(f"完成：{len(bank)} 題 -> {out}")
    beyond_h = [n for n, q in bank.items() if max(q["opts"]) > "H"]
    if beyond_h:
        print("含 I 以後選項的題號：", ", ".join(beyond_h))
    missing = 418 - len(bank)
    if missing:
        print(
            f"說明：有 {missing} 題為排序／拖曳配對題（答案在圖片中，無 A-Z 選項），"
            f"不適用選擇題介面，請直接用原始 PDF 練習這些題。"
        )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python parse_pdf_to_json.py <題庫.pdf>")
        sys.exit(1)
    main(sys.argv[1])
