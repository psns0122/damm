import streamlit as st
import requests
import uuid

BACKEND = "http://localhost:8080"
st.title("BRIQUE ChatBot")

# 1. 채팅 메시지 저장소 초기화
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = []

# 2. 기존 대화 내용 출력
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# 3. 사용자 입력창
if prompt := st.chat_input("질문을 입력하세요"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            payload = {
                "sessionId": st.session_state.session_id,
                "message": prompt,
                "debug": True,   # 디버그 보고 싶으면 True
            }

            response = requests.post(
                f"{BACKEND}/api/chat",   # ✅ 변경
                json=payload,
                timeout=60
            )

            if response.status_code == 200:
                result_json = response.json()

                # ✅ 새 응답 포맷
                bot_text = result_json.get("answer", "")
                st.markdown(bot_text)

                # 참고자료(citations) 표 출력
                st.subheader("참고 자료")
                citations = result_json.get("citations", [])
                if citations:
                    st.dataframe(citations, use_container_width=True)
                else:
                    st.write("(참고 자료 없음)")

                # debugInfo도 보고 싶으면
                debug_info = result_json.get("debugInfo")
                if debug_info:
                    with st.expander("디버그 정보"):
                        st.json(debug_info)

                st.session_state.messages.append({"role": "assistant", "content": bot_text})
            else:
                st.error(f"백엔드 에러: {response.status_code}\n{response.text}")

        except Exception as e:
            st.error(f"연결 실패: {e}")
