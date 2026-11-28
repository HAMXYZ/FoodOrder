# Community 7

> 29 nodes · cohesion 0.11

## Key Concepts

- [ConversationRAG](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L5) (10 connections)
- [ConversationMemory](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py#L4) (9 connections)
- [normalize_text()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L21) (7 connections)
- [search_menu()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L246) (7 connections)
- [retrieve.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L1) (6 connections)
- [.process_question()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L62) (6 connections)
- [chat()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/api.py#L113) (3 connections)
- [ChatRequest](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/api.py#L89) (3 connections)
- [api.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/api.py#L1) (3 connections)
- [.add_ai_response()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L170) (3 connections)
- [.retrieve()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L51) (3 connections)
- [description_score()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L186) (3 connections)
- [dish_name_score()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L116) (3 connections)
- [DocumentLike](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L523) (3 connections)
- [get_keywords()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py#L89) (3 connections)
- [.add_ai_message()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py#L15) (2 connections)
- [.add_user_message()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py#L9) (2 connections)
- [.get_history()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L180) (2 connections)
- [.__init__()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L7) (2 connections)
- [.is_context_question()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L21) (2 connections)
- [home()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/api.py#L99) (1 connections)
- [conversation.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py#L1) (1 connections)
- [conversation_rag.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py#L1) (1 connections)
- [.clear()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py#L44) (1 connections)
- [.get_history()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py#L21) (1 connections)
- *... and 4 more nodes in this community*

## Class Diagram

```mermaid
classDiagram
    class ChatRequest {
        +api.py()
    }
    class ConversationMemory {
        +conversation.py()
        +.__init__()
        +.add_user_message()
        +.add_ai_message()
        +.get_history()
        +.get_history_text()
        +.clear()
    }
    class ConversationRAG {
        +conversation_rag.py()
        +.__init__()
        +.is_context_question()
        +.retrieve()
        +.process_question()
        +.add_ai_response()
        +.get_history()
        +.clear()
    }
    class DocumentLike {
        +retrieve.py()
        +.__init__()
    }
    ChatRequest --> ConversationRAG
    ConversationMemory --> ConversationRAG
    ConversationRAG --> ChatRequest
    ConversationRAG --> ConversationMemory
```

## Relationships

- No strong cross-community connections detected

## Source Files

- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\RAG-Chatbot\api.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/api.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\RAG-Chatbot\conversation.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\RAG-Chatbot\conversation_rag.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/conversation_rag.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\RAG-Chatbot\retrieve.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/RAG-Chatbot/retrieve.py)

## Audit Trail

- EXTRACTED: 73 (80%)
- INFERRED: 18 (20%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*