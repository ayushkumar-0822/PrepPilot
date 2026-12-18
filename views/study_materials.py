"""Study Materials page: upload PDFs, read extracted text, search, take notes, keyword summary."""

from html import escape

import streamlit as st

from services import material_service as ms
from services import subject_service as ss
from views.components import empty_state, flash


def _upload(user, subjects):
    subject_map = {"No subject": None} | {s["name"]: s["id"] for s in subjects}
    c1, c2 = st.columns(2)
    subject_name = c1.selectbox("Subject", list(subject_map), index=1 if subjects else 0, key="mat_subject")
    subject_id = subject_map[subject_name]
    chapter_map = {"Whole subject": None}
    if subject_id:
        chapter_map |= {c["name"]: c["id"] for c in ss.get_chapters(user["id"], subject_id)}
    chapter_name = c2.selectbox("Chapter", list(chapter_map), key="mat_chapter", disabled=subject_id is None)

    with st.form("upload_material", clear_on_submit=True):
        uploaded = st.file_uploader("PDF file", type=["pdf"])
        title = st.text_input("Title (optional)")
        submitted = st.form_submit_button("Upload and extract text", type="primary")
    if submitted:
        if not uploaded:
            st.error("Choose a PDF file first.")
            return
        try:
            new_id = ms.save_material(user["id"], uploaded.name, uploaded.getvalue(), title or uploaded.name,
                                      subject_id, chapter_map[chapter_name])
            st.session_state["material_selected"] = new_id
            flash("success", "Material saved and text extracted.")
            st.rerun()
        except ms.MaterialError as e:
            st.error(str(e))


def _viewer(user, material_id):
    material = ms.get_material(user["id"], material_id)
    if not material:
        st.error("Material not found.")
        return
    st.subheader(material["title"])
    st.caption(f"{material['original_name']} · {material['page_count']} page(s) · uploaded "
               f"{material['uploaded_at'][:16]}")
    c1, c2, _ = st.columns([1, 1, 3])
    try:
        c1.download_button("Download PDF", ms.read_file(user["id"], material_id), material["original_name"],
                           "application/pdf")
    except ms.MaterialError as e:
        c1.warning(str(e))
    with c2.popover("Delete material"):
        if st.button("Yes, delete this file", key=f"del_mat_{material_id}"):
            ms.delete_material(user["id"], material_id)
            st.session_state.pop("material_selected", None)
            flash("success", "Material deleted.")
            st.rerun()

    text = material["extracted_text"]
    tab_text, tab_search, tab_notes, tab_summary = st.tabs(["Extracted text", "Search", "My notes",
                                                            "Keyword summary"])
    with tab_text:
        if not text.replace("=== Page", "").strip():
            st.warning("No text could be extracted. The PDF may contain scanned images only.")
        else:
            with st.container(height=450, border=True):
                st.markdown(f"<div style='white-space:pre-wrap;font-size:0.92rem'>{escape(text)}</div>",
                            unsafe_allow_html=True)
    with tab_search:
        query = st.text_input("Search within this document", key=f"search_{material_id}")
        if query:
            results = ms.search_text(text, query)
            st.caption(f"{len(results)} match(es){' (showing the first 50)' if len(results) == 50 else ''}")
            for r in results:
                st.markdown(f"**Page {r['page']}:** {r['snippet']}")
    with tab_notes:
        notes = st.text_area("Personal notes", material["notes"], height=300, key=f"notes_{material_id}")
        if st.button("Save notes", key=f"save_notes_{material_id}", type="primary"):
            ms.save_notes(user["id"], material_id, notes)
            flash("success", "Notes saved.")
            st.rerun()
    with tab_summary:
        st.info("This summary is generated automatically by picking sentences that contain the document's most "
                "frequent keywords. It is a reading aid only and is not verified or guaranteed to be accurate.")
        count = st.slider("Number of sentences", 3, 15, 6, key=f"sum_n_{material_id}")
        sentences, keywords = ms.keyword_summary(text, count)
        if not sentences:
            empty_state("Not enough text to summarise.")
        else:
            st.markdown("**Top keywords:** " + ", ".join(keywords))
            for s in sentences:
                st.markdown(f"- {s}")


def render(user):
    st.title("Study Materials")
    subjects = ss.get_subjects(user["id"])
    with st.expander("Upload a PDF", expanded=not ms.get_materials(user["id"])):
        _upload(user, subjects)

    filter_map = {"All subjects": None} | {s["name"]: s["id"] for s in subjects}
    chosen = st.selectbox("Show materials for", list(filter_map))
    materials = ms.get_materials(user["id"], filter_map[chosen])
    if not materials:
        empty_state("No study materials uploaded yet.")
        return

    labels = {f"{m['title']}  ·  {m['subject_name'] or 'No subject'}"
              f"{' / ' + m['chapter_name'] if m['chapter_name'] else ''}  ·  {m['page_count']} pages": m["id"]
              for m in materials}
    current = st.session_state.get("material_selected")
    index = list(labels.values()).index(current) if current in labels.values() else 0
    label = st.radio("Your materials", list(labels), index=index)
    st.session_state["material_selected"] = labels[label]
    st.divider()
    _viewer(user, labels[label])
