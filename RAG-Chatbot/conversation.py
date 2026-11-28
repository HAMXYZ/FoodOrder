from collections import deque


class ConversationMemory:

    def __init__(self, max_turns=5):
        self.history = deque(maxlen=max_turns * 2)

    def add_user_message(self, message):
        self.history.append({
            "role": "user",
            "content": message
        })

    def add_ai_message(self, message):
        self.history.append({
            "role": "assistant",
            "content": message
        })

    def get_history(self):
        return list(self.history)

    def get_history_text(self):

        if not self.history:
            return "Chưa có lịch sử hội thoại."

        text = []

        for message in self.history:

            if message["role"] == "user":
                role = "Người dùng"
            else:
                role = "Chatbot"

            text.append(
                f"{role}: {message['content']}"
            )

        return "\n".join(text)

    def clear(self):
        self.history.clear()