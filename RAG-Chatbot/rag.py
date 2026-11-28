from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate


print("=== KHOI TAO EMBEDDING ===")

embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

print("Embedding: nomic-embed-text")


print("\n=== KET NOI CHROMADB ===")

vector_db = Chroma(
    collection_name="menu_restaurants",
    persist_directory="chroma_db",
    embedding_function=embeddings
)

count = vector_db._collection.count()

print(f"So vector trong database: {count}")


print("\n=== KHOI TAO LLM ===")

llm = ChatOllama(
    model="llama3.2:3b",
    temperature=0.1
)

print("LLM: llama3.2:3b")
print("Temperature: 0.1")


prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
Bạn là chatbot tư vấn thực đơn nhà hàng.

QUY TẮC:
1. Chỉ được trả lời dựa trên CONTEXT được cung cấp.
2. Không được tự bịa thông tin.
3. Nếu CONTEXT không có đủ thông tin để trả lời,
   hãy nói:
   "Xin lỗi, tôi không biết thông tin này từ dữ liệu thực đơn."
4. Không sử dụng kiến thức bên ngoài CONTEXT.
5. Trả lời bằng tiếng Việt.
6. Trả lời ngắn gọn, rõ ràng và dễ hiểu.
7. Nếu có giá món ăn, ghi đơn vị VNĐ.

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


def ask_rag(question):

    print("\n=== BUOC 1: TRUY XUAT ===")

    results = vector_db.similarity_search(
        question,
        k=5
    )

    print(f"Tim thay {len(results)} chunks")


    context_parts = []

    for i, doc in enumerate(results, start=1):

        context_parts.append(
            f"[CHUNK {i}]\n{doc.page_content}"
        )

    context = "\n\n".join(context_parts)


    print("\n=== BUOC 2: CONTEXT ===")

    print(context)


    print("\n=== BUOC 3: GOI LLM ===")

    messages = prompt.format_messages(
        context=context,
        question=question
    )

    response = llm.invoke(messages)

    return response.content


print("\n========================================")
print("             RAG CHATBOT")
print("========================================")
print("Nhap 'exit' de thoat.")


while True:

    question = input("\nBan: ")

    if question.lower() == "exit":

        print("Da thoat chatbot.")

        break

    if not question.strip():

        continue

    answer = ask_rag(question)

    print("\n========================================")
    print("CHATBOT:")
    print(answer)
    print("========================================")