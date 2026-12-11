"""Streamlit demo UI. Talks to the FastAPI backend only."""
import base64
import io
import os

from PIL import Image
import requests
import streamlit as st
import streamlit.components.v1

API = os.environ.get("JEWELAI_API", "http://localhost:8000")
# Generating can be slow: the similarity model downloads on first use and slots may retry.
GENERATE_TIMEOUT = 600
BADGE = {"Low": "🟢 Low", "Medium": "🟡 Medium", "High": "🔴 High"}

st.set_page_config(page_title="JewelAI", layout="wide")


def call(method, path, timeout=120, **kw):
    headers = {"Authorization": f"Bearer {st.session_state.get('token', '')}"}
    try:
        r = requests.request(method, f"{API}{path}", headers=headers, timeout=timeout, **kw)
    except requests.RequestException:
        st.error("Could not get a reply from the API. Check that it is running, then try again.")
        st.stop()
    if r.status_code == 401 and st.session_state.get("token"):
        st.session_state.clear()  # session expired: sign in again
        st.session_state["notice_login"] = "Session expired. Please sign in again."
        st.rerun()
    return r


def square_image(design_id, size=512):
    """Fetch the image and crop/resize it to a square so all cards line up."""
    r = call("GET", f"/designs/{design_id}/image")
    if not r.ok:
        return None
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    side = min(img.size)
    left, top = (img.width - side) // 2, (img.height - side) // 2
    return img.crop((left, top, left + side, top + side)).resize((size, size))


def show_error(r):
    try:
        message = r.json().get("detail", "Something went wrong")
        if isinstance(message, list):  # request did not pass validation
            message = "Please check your input (for example a prompt that is too short or too long)."
    except ValueError:  # the server sent something that is not JSON
        message = f"Server error ({r.status_code}). Check the API terminal for details."
    st.error(message)


def login_page():
    st.title("JewelAI")
    if "notice_login" in st.session_state:
        st.info(st.session_state.pop("notice_login"))
    st.caption("Demo accounts: a@demo.test, b@demo.test, c@demo.test, reviewer@demo.test (password in README)")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    if st.button("Sign in"):
        r = call("POST", "/auth/login", json={"email": email, "password": password})
        if r.ok:
            st.session_state.update(token=r.json()["token"], name=r.json()["name"],
                                    role=r.json().get("role", "jeweller"))
            st.rerun()
        else:
            show_error(r)


def design_card(d, key):
    img = square_image(d["id"])
    if img:
        st.image(img, width="stretch")
    # Fixed-height info box: every card's buttons start at the same height.
    with st.container(height=230, border=False):
        st.write(f"**Similarity:** {BADGE[d['similarity_level']]} ({d['similarity']}%)")
        st.write(f"**Quality:** {d['quality']}")
        st.write(f"**Status:** {d['status']}")
        if d["status"] == "Rejected":
            st.error(f"Rejected by reviewer: {d.get('review_note') or 'no reason given'}")
        if d["attempts"] > 1:
            st.caption(f"Regenerated {d['attempts'] - 1} time(s) to avoid a match")
        if d["similarity_level"] == "High":
            if d["match_source"] == "protected":
                st.warning("Too close to a protected design of another jeweller. Regenerate.")
            else:
                st.warning("Possible similarity. Regenerate or send for review.")
    # Always the same three buttons, so cards stay level.
    if st.button("Approve", key=f"a{key}", disabled=not d["can_approve"], width="stretch"):
        r = call("POST", f"/designs/{d['id']}/approve")
        if r.ok:
            st.session_state["notice"] = f"Record created: {r.json()['record_id']}"
            st.rerun()  # redraw so the status and the Download button are up to date
        else:
            show_error(r)
    review_off = d["status"] != "Draft"
    if st.button("Send for review", key=f"r{key}", disabled=review_off, width="stretch"):
        call("POST", f"/designs/{d['id']}/review")
        st.rerun()
    if st.button("Download", key=f"d{key}", disabled=d["status"] != "Approved", width="stretch"):
        r = call("POST", f"/designs/{d['id']}/download")
        if r.ok:
            st.download_button("Save image", r.content, file_name=f"{d['id']}.png",
                               key=f"s{key}", width="stretch")
        else:
            show_error(r)


def show_rows(designs, prefix):
    """One row of 4 cards at a time, so a tall card never pushes down other columns."""
    for start in range(0, len(designs), 4):
        cols = st.columns(4, vertical_alignment="top")
        for offset, d in enumerate(designs[start : start + 4]):
            with cols[offset]:
                design_card(d, f"{prefix}{start + offset}")


def create_page():
    st.header("Create design")
    prompt = st.text_area("Describe the design (max 1000 characters)", max_chars=1000)
    if st.button("Generate") and prompt.strip():
        with st.spinner("Generating..."):
            r = call("POST", "/designs/generate", timeout=GENERATE_TIMEOUT,
                     json={"prompt": prompt, "count": 4})
        if r.ok:
            st.session_state["latest"] = r.json()
        else:
            show_error(r)
    latest = st.session_state.get("latest", [])
    if latest:  # show the current status, not the one from when they were generated
        r = call("GET", "/designs")
        if r.ok:
            current = {d["id"]: d for d in r.json()}
            latest = [current.get(d["id"], d) for d in latest]
    show_rows(latest, "new")
    st.caption("Sample images only. A similarity score is a warning, not proof of originality.")


def gallery_page():
    st.header("My designs")
    designs = call("GET", "/designs").json()
    show_rows(designs, "g")


def records_page():
    st.header("Design records")
    rows = call("GET", "/records").json()
    if not rows:
        st.info("No approved designs yet.")
        return
    st.dataframe(rows, width="stretch")
    st.subheader("Ownership report")
    record_id = st.selectbox("Record", [r["record_id"] for r in rows])
    r = call("GET", f"/records/{record_id}/report")
    if r.ok:
        st.download_button("Download report (open it and print or save as PDF)", r.content,
                           file_name=f"{record_id}.html", mime="text/html")
    st.caption("The report shows when the design was approved here. It is not legal proof of ownership.")
    model_section(record_id)
    passport_section(record_id)


def show_glb(data):
    """Rotatable viewer. The viewer script is loaded from a CDN, so it needs internet."""
    page = (
        '<script type="module" src="https://cdn.jsdelivr.net/npm/@google/model-viewer@4.0.0/'
        'dist/model-viewer.min.js"></script>'
        '<model-viewer camera-controls auto-rotate style="width:100%;height:400px" '
        f'src="data:model/gltf-binary;base64,{base64.b64encode(data).decode()}"></model-viewer>'
    )
    if hasattr(st, "iframe"):
        st.iframe(page, height=420)
    else:  # older Streamlit
        st.components.v1.html(page, height=420)


def model_section(record_id):
    st.subheader("3D preview")
    r = call("GET", f"/records/{record_id}/model3d")
    if r.ok:
        show_glb(r.content)
        st.download_button("Download 3D file (GLB)", r.content, file_name=f"{record_id}.glb",
                           mime="model/gltf-binary")
    elif st.button("Generate 3D", key=f"3d{record_id}"):
        with st.spinner("Making the 3D model (this can take several minutes on a CPU)..."):
            made = call("POST", f"/records/{record_id}/model3d", timeout=1000)
        if made.ok:
            st.rerun()
        else:
            show_error(made)
    st.caption("The back is guessed from one image. A preview only, not for casting.")


def passport_section(record_id):
    st.subheader("Jewellery passport (QR for the finished piece)")
    r = call("GET", f"/records/{record_id}/passport")
    if r.ok:
        st.write("Passport page:", r.json()["url"])
        qr = call("GET", f"/records/{record_id}/passport/qr")
        if qr.ok:
            st.image(qr.content, width=200)
            st.download_button("Download QR", qr.content, file_name=f"{record_id}-qr.png",
                               mime="image/png")
        else:
            st.error("Could not make the QR image. Run: python -m pip install qrcode, then restart the API.")
        st.caption("Details cannot be changed after the passport is created.")
        return
    with st.form(f"passport_{record_id}"):
        c1, c2 = st.columns(2)
        carat = c1.number_input("Gold carat", 1, 24, 22)
        weight = c2.number_input("Gold weight (g)", 0.1, 100000.0, 10.0)
        stone_text = st.text_input("Stones (name, or name:count, or name:count:carat; comma separated)",
                                   placeholder="Diamond:12:0.5, Ruby:1:0.3")
        maker = st.text_input("Maker / workshop")
        made_on = st.date_input("Made on")
        notes = st.text_input("Notes (optional)")
        if st.form_submit_button("Create passport and QR"):
            stones = []
            for part in [p for p in stone_text.split(",") if p.strip()]:
                bits = [b.strip() for b in part.split(":")]
                try:
                    if not bits[0]:
                        raise ValueError
                    stones.append({"kind": bits[0],
                                   "count": int(bits[1]) if len(bits) > 1 else 1,
                                   "carat": float(bits[2]) if len(bits) > 2 else 0})
                except (IndexError, ValueError):
                    st.error(f"Could not read stone: {part}")
                    return
            r = call("POST", f"/records/{record_id}/passport", json={
                "gold_carat": int(carat), "gold_weight_g": float(weight), "stones": stones,
                "maker": maker, "made_on": str(made_on), "notes": notes})
            if r.ok:
                st.rerun()
            else:
                show_error(r)


def library_page():
    st.header("Reference library")
    info = call("GET", "/library")
    if info.ok:
        st.metric("Images in the library", info.json()["count"])
    st.caption("New designs are compared with these images. Only upload images you have the right to use.")
    uploads = st.file_uploader("Add images", type=["png", "jpg", "jpeg", "webp"],
                               accept_multiple_files=True,
                               key=f"uploader{st.session_state.get('uploader_round', 0)}")
    if uploads and st.button("Add to library"):
        added, failed = 0, []
        with st.spinner("Adding images (the first one can be slow while the model loads)..."):
            for f in uploads:
                r = call("POST", "/library/upload", timeout=GENERATE_TIMEOUT,
                         params={"filename": f.name}, data=f.getvalue())
                if r.ok:
                    added += 1
                else:
                    failed.append(f"{f.name}: {r.json().get('detail', 'failed')}")
        st.session_state["uploader_round"] = st.session_state.get("uploader_round", 0) + 1
        st.session_state["notice"] = f"Added {added} image(s)." + (
            " Problems: " + "; ".join(failed) if failed else "")
        st.rerun()


def review_page():
    st.header("Review queue")
    queue = call("GET", "/review/queue").json()
    if not queue:
        st.info("Nothing is waiting for review.")
        return
    for item in queue:
        left, right = st.columns([1, 2], vertical_alignment="top")
        with left:
            r = call("GET", f"/review/{item['design_id']}/image")
            if r.ok:
                st.image(r.content, width="stretch")
        with right:
            st.write(f"**Jeweller:** {item['tenant_id']}")
            st.write(f"**Prompt:** {item['prompt']}")
            st.write(f"**Similarity:** {BADGE[item['similarity_level']]} ({item['similarity']}%, "
                     f"matched against {item['match_source']} designs)")
            st.write(f"**Quality:** {item['quality']}  |  **Tries:** {item['attempts']}")
            note = st.text_input("Note for the jeweller", key=f"n{item['design_id']}")
            c1, c2 = st.columns(2)
            for column, label, decision in ((c1, "Approve", "approve"), (c2, "Reject", "reject")):
                if column.button(label, key=f"{decision}{item['design_id']}", width="stretch"):
                    res = call("POST", f"/review/{item['design_id']}/decision",
                               json={"decision": decision, "note": note})
                    if res.ok:
                        st.session_state["notice"] = f"Design {decision}d."
                        st.rerun()
                    else:
                        show_error(res)
        st.divider()


if "token" not in st.session_state:
    login_page()
else:
    is_reviewer = st.session_state.get("role") == "reviewer"
    pages = ({"Review queue": review_page, "Reference library": library_page} if is_reviewer else
             {"Create": create_page, "My designs": gallery_page, "Records": records_page})
    page = st.sidebar.radio("Menu", list(pages))
    st.sidebar.write(st.session_state["name"])
    try:
        source = requests.get(f"{API}/status", timeout=5).json()["image_provider"]
    except Exception:
        source = "unknown"
    if not is_reviewer:
        if source == "cloudflare":
            st.sidebar.caption("Image source: FLUX (Cloudflare)")
        else:
            st.sidebar.warning("Image source: placeholder shapes. Cloudflare keys not loaded.")
    if st.sidebar.button("Sign out"):
        try:
            call("POST", "/auth/logout")
        finally:
            st.session_state.clear()
        st.rerun()
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))
    pages[page]()
