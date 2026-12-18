"""
PDF study materials: safe local storage, text extraction with PyMuPDF, search,
personal notes and a simple keyword-based extractive summary (no external AI).
"""

import os
import re
import uuid
from collections import Counter

import pymupdf  # PyMuPDF (text extraction)

from database.db_manager import BASE_DIR, execute, fetch_all, fetch_one

def upload_dir():
    """Folder for uploaded PDFs (tests point PREPPILOT_UPLOADS at a temporary folder)."""
    return os.environ.get("PREPPILOT_UPLOADS", os.path.join(BASE_DIR, "uploads"))
MAX_FILE_MB = 25
PAGE_MARKER = "\n\n=== Page {} ===\n"

STOPWORDS = set("""a about above after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have having he
her here hers herself him himself his how i if in into is it its itself just me more most my myself no nor not now of
off on once only or other our ours ourselves out over own same she should so some such than that the their theirs
them themselves then there these they this those through to too under until up very was we were what when where which
while who whom why will with would you your yours yourself yourselves shall may must per also etc e.g i.e""".split())


class MaterialError(Exception):
    pass


def safe_filename(name):
    """Keep only letters, digits, dot, dash and underscore; add a random prefix so names never clash."""
    base = os.path.basename(name or "document.pdf")
    stem, _ = os.path.splitext(base)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")[:60] or "document"
    return f"{uuid.uuid4().hex[:12]}_{stem}.pdf"


def extract_text(pdf_bytes):
    """Returns (text_with_page_markers, page_count). Raises MaterialError for unreadable files."""
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            if doc.needs_pass:
                raise MaterialError("This PDF is password protected.")
            pages = [PAGE_MARKER.format(i + 1) + page.get_text("text") for i, page in enumerate(doc)]
            return "".join(pages).strip(), len(pages)
    except MaterialError:
        raise
    except Exception as exc:
        raise MaterialError(f"Could not read this PDF ({exc}).")


def save_material(user_id, file_name, pdf_bytes, title, subject_id=None, chapter_id=None):
    if not pdf_bytes.startswith(b"%PDF"):
        raise MaterialError("This file is not a PDF.")
    if len(pdf_bytes) > MAX_FILE_MB * 1024 * 1024:
        raise MaterialError(f"Files must be smaller than {MAX_FILE_MB} MB.")
    if subject_id and not fetch_one("SELECT id FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id)):
        raise MaterialError("Subject not found.")
    text, pages = extract_text(pdf_bytes)

    user_dir = os.path.join(upload_dir(), str(int(user_id)))
    os.makedirs(user_dir, exist_ok=True)
    relative_path = os.path.join(str(int(user_id)), safe_filename(file_name))   # relative to uploads/
    with open(os.path.join(upload_dir(), relative_path), "wb") as f:
        f.write(pdf_bytes)

    new_id, _ = execute(
        "INSERT INTO study_materials (user_id, subject_id, chapter_id, title, original_name, stored_path, page_count, "
        "extracted_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, subject_id, chapter_id, (title or file_name).strip(), file_name,
         relative_path, pages, text))
    return new_id


def _full_path(material):
    return os.path.join(upload_dir(), material["stored_path"])


def get_materials(user_id, subject_id=None):
    sql = ("SELECT m.id, m.title, m.original_name, m.page_count, m.uploaded_at, m.subject_id, m.chapter_id, "
           "s.name AS subject_name, c.name AS chapter_name, length(m.extracted_text) AS text_length "
           "FROM study_materials m LEFT JOIN subjects s ON s.id = m.subject_id "
           "LEFT JOIN chapters c ON c.id = m.chapter_id WHERE m.user_id = ?")
    params = [user_id]
    if subject_id:
        sql += " AND m.subject_id = ?"
        params.append(subject_id)
    return fetch_all(sql + " ORDER BY m.uploaded_at DESC", params)


def get_material(user_id, material_id):
    return fetch_one("SELECT * FROM study_materials WHERE id = ? AND user_id = ?", (material_id, user_id))


def read_file(user_id, material_id):
    material = get_material(user_id, material_id)
    if not material:
        raise MaterialError("Material not found.")
    path = _full_path(material)
    if not os.path.exists(path):
        raise MaterialError("The stored file is missing.")
    with open(path, "rb") as f:
        return f.read()


def save_notes(user_id, material_id, notes):
    execute("UPDATE study_materials SET notes = ? WHERE id = ? AND user_id = ?", (notes, material_id, user_id))


def delete_material(user_id, material_id):
    material = get_material(user_id, material_id)
    if not material:
        return
    path = _full_path(material)
    if os.path.exists(path):
        os.remove(path)
    execute("DELETE FROM study_materials WHERE id = ? AND user_id = ?", (material_id, user_id))


def _split_pages(text):
    parts = re.split(r"=== Page (\d+) ===", text)
    pages = []
    for i in range(1, len(parts), 2):
        pages.append((int(parts[i]), parts[i + 1]))
    return pages or [(1, text)]


def search_text(text, query, context=80, limit=50):
    """Case-insensitive search. Returns [{page, snippet}] with the match wrapped in ** for highlighting."""
    query = query.strip()
    if not query:
        return []
    results = []
    pattern = re.compile(re.escape(query), re.IGNORECASE)
    for page_no, page_text in _split_pages(text):
        flat = re.sub(r"\s+", " ", page_text)
        for match in pattern.finditer(flat):
            start, end = max(0, match.start() - context), min(len(flat), match.end() + context)
            snippet = ("…" if start else "") + flat[start:match.start()] + "**" + match.group(0) + "**" + \
                flat[match.end():end] + ("…" if end < len(flat) else "")
            results.append({"page": page_no, "snippet": snippet})
            if len(results) >= limit:
                return results
    return results


def keyword_summary(text, num_sentences=6, num_keywords=12):
    """Extractive summary: score each sentence by how many frequent keywords it contains
    and return the top sentences in their original order. Not verified - only a reading aid."""
    clean = re.sub(r"=== Page \d+ ===", " ", text)
    clean = re.sub(r"\s+", " ", clean)
    words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]{2,}", clean)]
    freq = Counter(w for w in words if w not in STOPWORDS)
    if not freq:
        return [], []
    keywords = [w for w, _ in freq.most_common(num_keywords)]
    top = freq.most_common(1)[0][1]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if 40 <= len(s.strip()) <= 400]
    scored = []
    for index, sentence in enumerate(sentences):
        tokens = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]{2,}", sentence)]
        if not tokens:
            continue
        score = sum(freq[t] / top for t in tokens if t not in STOPWORDS) / len(tokens) ** 0.5
        scored.append((score, index, sentence))
    best = sorted(sorted(scored, reverse=True)[:num_sentences], key=lambda x: x[1])
    return [s for _, _, s in best], keywords
