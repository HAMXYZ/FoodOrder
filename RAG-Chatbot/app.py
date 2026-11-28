import streamlit as st
import requests


# ==========================================
# CAU HINH TRANG
# ==========================================

st.set_page_config(
    page_title="RAG Chatbot - Thực đơn nhà hàng",
    page_icon="🍜",
    layout="centered"
)


# ==========================================
# TIEU DE
# ==========================================

st.title("🍜 RAG Chatbot - Tư vấn thực đơn")

st.write(
    "Chatbot sử dụng dữ liệu thực đơn nhà hàng "
    "để trả lời câu hỏi của người dùng."
)


# ==========================================
# URL FASTAPI
# ==========================================

API_URL = "http://127.0.0.1:8000/chat"


# ==========================================
# O NHAP CAU HOI
# ==========================================

question = st.text_input(
    "Nhập câu hỏi:",
    placeholder="Ví dụ: Phở Tái Nạm bao nhiêu tiền?"
)


# ==========================================
# NUT GUI
# ==========================================

if st.button("💬 Gửi câu hỏi"):

    if not question.strip():

        st.warning("Vui lòng nhập câu hỏi.")

    else:

        try:

            # ----------------------------------
            # GOI FASTAPI
            # ----------------------------------

            response = requests.post(
                API_URL,
                json={
                    "question": question
                },
                timeout=120
            )


            # ----------------------------------
            # KIEM TRA RESPONSE
            # ----------------------------------

            if response.status_code == 200:

                data = response.json()


                # ==============================
                # HIEN THI CAU TRA LOI
                # ==============================

                st.subheader("🤖 Câu trả lời")

                st.success(data["answer"])


                # ==============================
                # HIEN THI THONG TIN RAG
                # ==============================

                st.subheader("📚 Nguồn trích dẫn")

                st.write(
                    f"Hệ thống đã truy xuất "
                    f"**{data['chunks_retrieved']} chunks** "
                    f"từ Vector Database."
                )


                # ==============================
                # HIEN THI QUESTION
                # ==============================

                with st.expander("🔎 Xem câu hỏi"):

                    st.write(data["question"])


            else:

                st.error(
                    f"API trả về lỗi: {response.status_code}"
                )

                st.code(response.text)


        except requests.exceptions.ConnectionError:

            st.error(
                "Không thể kết nối đến FastAPI. "
                "Hãy kiểm tra server Uvicorn đang chạy."
            )


        except requests.exceptions.Timeout:

            st.error(
                "LLM phản hồi quá lâu. "
                "Vui lòng thử lại."
            )


        except Exception as e:

            st.error(
                f"Có lỗi xảy ra: {str(e)}"
            )


# ==========================================
# THONG TIN HE THONG
# ==========================================

st.divider()

st.caption(
    "RAG Chatbot | Embedding: nomic-embed-text | "
    "LLM: llama3.2:3b | Vector DB: ChromaDB"
)