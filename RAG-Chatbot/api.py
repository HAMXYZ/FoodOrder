from fastapi import FastAPI
from pydantic import BaseModel

from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate

from conversation_rag import ConversationRAG


# ==================================================
# FASTAPI
# ==================================================

app = FastAPI(
    title="RAG Chatbot API",
    description="API chatbot tư vấn thực đơn nhà hàng",
    version="1.0.0"
)


# ==================================================
# LLAMA 3.2
# ==================================================

llm = ChatOllama(
    model="llama3.2:3b",
    temperature=0.1
)


# ==================================================
# CONVERSATION RAG
# ==================================================

conversation = ConversationRAG(
    max_turns=5
)


# ==================================================
# PROMPT
# ==================================================

prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
Bạn là chatbot tư vấn thực đơn nhà hàng.

QUY TẮC:

1. Chỉ được trả lời dựa trên CONTEXT.
2. Không được tự bịa thông tin.
3. Không sử dụng kiến thức bên ngoài CONTEXT.
4. Nếu CONTEXT không có thông tin phù hợp,
   hãy nói:

"Xin lỗi, tôi không tìm thấy thông tin phù hợp
trong dữ liệu thực đơn."

5. Trả lời bằng tiếng Việt.
6. Trả lời ngắn gọn, rõ ràng.
7. Nếu có giá món ăn, ghi đơn vị VNĐ.
8. Nếu người dùng hỏi giá,
   ưu tiên trả đúng tên món và giá.
9. Nếu người dùng hỏi nhà hàng,
   trả đúng tên nhà hàng trong CONTEXT.

CONTEXT:
{context}
"""
    ),
    (
        "human",
        """
CÂU HỎI:
{question}

Hãy trả lời dựa CHỈ trên CONTEXT.
"""
    )
])


# ==================================================
# REQUEST
# ==================================================

class ChatRequest(BaseModel):

    question: str


# ==================================================
# HOME
# ==================================================

@app.get("/")
def home():

    return {
        "message": "RAG Chatbot API đang hoạt động",
        "endpoint": "/chat",
        "docs": "/docs"
    }


# ==================================================
# CHAT
# ==================================================

@app.post("/chat")
def chat(request: ChatRequest):

    # ----------------------------------------------
    # 1. CONVERSATION + RETRIEVAL
    # ----------------------------------------------

    conversation_result = (
        conversation.process_question(
            request.question
        )
    )

    results = (
        conversation_result["results"]
    )

    # ----------------------------------------------
    # 2. KHÔNG CÓ KẾT QUẢ
    # ----------------------------------------------

    if not results:

        answer = (
            "Xin lỗi, tôi không tìm thấy thông tin "
            "phù hợp trong dữ liệu thực đơn."
        )

        conversation.add_ai_response(
            answer
        )

        return {

            "question":
                request.question,

            "answer":
                answer,

            "chunks_retrieved":
                0,

            "retrieved":
                [],

            "last_dish":
                conversation.last_dish
        }

    # ----------------------------------------------
    # 3. TẠO CONTEXT
    # ----------------------------------------------

    context_parts = []

    for i, result in enumerate(
        results,
        start=1
    ):

        metadata = result["metadata"]

        context_parts.append(
            f"""
[MÓN {i}]

Mã món:
{metadata.get("dish_code", "")}

Tên món:
{metadata.get("dish_name", "")}

Nhà hàng:
{metadata.get("restaurant", "")}

Giá:
{metadata.get("price", "")} VNĐ

Thông tin:
{result["document"]}
"""
        )

    context = "\n\n".join(
        context_parts
    )

    # ----------------------------------------------
    # 4. TẠO PROMPT
    # ----------------------------------------------

    messages = prompt.format_messages(

        context=context,

        question=request.question
    )

    # ----------------------------------------------
    # 5. LLAMA 3.2
    # ----------------------------------------------

    response = llm.invoke(
        messages
    )

    answer = response.content

    # ----------------------------------------------
    # 6. LƯU CÂU TRẢ LỜI
    # ----------------------------------------------

    conversation.add_ai_response(
        answer
    )

    # ----------------------------------------------
    # 7. THÔNG TIN RETRIEVED
    # ----------------------------------------------

    retrieved = []

    for result in results:

        metadata = result["metadata"]

        retrieved.append({

            "dish_code":
                metadata.get("dish_code"),

            "dish_name":
                metadata.get("dish_name"),

            "restaurant":
                metadata.get("restaurant"),

            "price":
                metadata.get("price"),

            "score":
                result["score"]
        })

    # ----------------------------------------------
    # 8. TRẢ RESPONSE
    # ----------------------------------------------

    return {

        "question":
            request.question,

        "answer":
            answer,

        "chunks_retrieved":
            len(results),

        "retrieved":
            retrieved,

        "last_dish":
            conversation.last_dish
    }