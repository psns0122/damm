import streamlit as st
import requests
import uuid
from datetime import datetime

BACKEND = "http://127.0.0.1:8080"

st.set_page_config(page_title="BRIQUE ChatBot", page_icon="🧱", layout="wide")
st.title("BRIQUE ChatBot (v4 Agent)")

# -----------------------------
# Sidebar: Sources + Rebuild
# -----------------------------
with st.sidebar:
    st.header("📚 참고자료 목록")

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("목록 새로고침", use_container_width=True):
            st.session_state["_refresh_sources"] = str(uuid.uuid4())
    with col_b:
        if st.button("인덱스 재구축", use_container_width=True):
            try:
                r = requests.post(f"{BACKEND}/api/ingest/rebuild", timeout=600)
                if r.status_code == 200:
                    st.success("재구축 요청 완료")
                else:
                    st.error(f"재구축 실패: {r.status_code}\n{r.text}")
            except Exception as e:
                st.error(f"재구축 호출 실패: {e}")

    st.divider()

    # Sources list
    try:
        # refresh trigger (optional)
        _ = st.session_state.get("_refresh_sources", "")
        s = requests.get(f"{BACKEND}/api/sources", timeout=10).json()
        files = s.get("files", [])
        if files:
            for f in files:
                name = f.get("name") if isinstance(f, dict) else str(f)
                st.write("•", name)
        else:
            st.caption("(파일 없음)")
    except Exception as e:
        st.caption(f"목록 로딩 실패: {e}")

    st.divider()

    # debug controls
    st.subheader("⚙️ 옵션")
    show_debug = st.toggle("디버그 정보 보기", value=False)
    show_sources = st.toggle("참고자료 표 보기", value=True)
    request_timeout = st.slider("요청 타임아웃(초)", 10, 180, 60, 10)

# -----------------------------
# Session state init
# -----------------------------
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = []  # {"role": "user"|"assistant", "content": "...", "meta": {...optional}}

# -----------------------------
# Render history
# -----------------------------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        meta = msg.get("meta") or {}
        if show_sources and msg["role"] == "assistant":
            sources = meta.get("sources", [])
            if sources:
                st.caption("참고자료")
                st.dataframe(sources, use_container_width=True, hide_index=True)

# -----------------------------
# Chat input
# -----------------------------
prompt = st.chat_input("질문을 입력하세요")
if prompt:
    # user
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # assistant
    with st.chat_message("assistant"):
        try:
            payload = {
                # ✅ 백엔드 AskRequest 스키마에 맞춤
                "session_id": st.session_state.session_id,
                "question": prompt,
            }

            res = requests.post(
                f"{BACKEND}/api/agent/ask",
                json=payload,
                timeout=int(request_timeout),
            )

            if res.status_code != 200:
                st.error(f"백엔드 에러: {res.status_code}\n{res.text}")
            else:
                data = res.json()

                answer = data.get("answer", "")
                routed_docs = data.get("routed_docs", [])
                sources = data.get("sources", [])
                verified = data.get("verified", False)
                verify_reason = data.get("verify_reason", "")
                debug_steps = data.get("debug_steps", [])

                # main answer
                st.markdown(answer if answer else "(빈 응답)")

                # small status line
                status = "✅ 근거 충분" if verified else "⚠️ 근거 약함"
                sub = f"{status}"
                if verify_reason:
                    sub += f" · {verify_reason}"
                st.caption(sub)

                # routed docs
                if routed_docs:
                    with st.expander("라우팅 결과", expanded=False):
                        for d in routed_docs:
                            st.write("•", d)

                # sources table
                if show_sources:
                    with st.expander("참고자료", expanded=True):
                        if sources:
                            st.dataframe(sources, use_container_width=True, hide_index=True)
                        else:
                            st.write("(참고자료 없음)")

                # debug
                if show_debug:
                    with st.expander("디버그 로그(debug_steps)", expanded=False):
                        st.json({
                            "timestamp": datetime.utcnow().isoformat() + "Z",
                            "session_id": st.session_state.session_id,
                            "debug_steps": debug_steps,
                        })

                # save assistant message (only answer text, meta separately)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer if answer else "(빈 응답)",
                    "meta": {
                        "routed_docs": routed_docs,
                        "sources": sources,
                        "verified": verified,
                        "verify_reason": verify_reason,
                        "debug_steps": debug_steps if show_debug else [],
                    }
                })

        except Exception as e:
            st.error(f"연결 실패: {e}")
