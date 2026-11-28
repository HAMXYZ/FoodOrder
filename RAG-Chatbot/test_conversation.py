from conversation_rag import ConversationRAG


conversation = ConversationRAG(
    max_turns=5
)


questions = [
    "Phở Tái Nạm bao nhiêu tiền?",
    "Món này ở nhà hàng nào?",
    "Còn Phở Chín?",
    "Món này bao nhiêu tiền?"
]


for question in questions:

    print()
    print("=" * 60)

    print("CÂU HỎI:")
    print(question)

    result = conversation.process_question(
        question
    )

    print()
    print("MÓN HIỆN TẠI:")

    print(
        result["last_dish"]
    )

    print()
    print("KẾT QUẢ RETRIEVAL:")

    for item in result["results"]:

        metadata = item["metadata"]

        print(
            f"- {metadata.get('dish_code')} | "
            f"{metadata.get('dish_name')} | "
            f"{metadata.get('price')} VNĐ | "
            f"score={item['score']}"
        )