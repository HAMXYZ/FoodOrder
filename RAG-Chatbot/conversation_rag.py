from conversation import ConversationMemory
from retrieve import search_menu


class ConversationRAG:

    def __init__(self, max_turns=5):

        # Bộ nhớ hội thoại
        self.memory = ConversationMemory(
            max_turns=max_turns
        )

        # Lưu món gần nhất
        self.last_dish = None

    # ==================================================
    # KIỂM TRA CÂU HỎI CÓ PHỤ THUỘC VÀO MÓN TRƯỚC KHÔNG
    # ==================================================

    def is_context_question(self, question):

        question_lower = question.lower().strip()

        context_keywords = [
            "món này",
            "món đó",
            "món trên",
            "món vừa rồi",
            "món này bao nhiêu",
            "món đó bao nhiêu",
            "còn bao nhiêu",
            "giá bao nhiêu",
            "bao nhiêu tiền",
            "ở nhà hàng nào",
            "nhà hàng nào",
            "ở đâu"
        ]

        for keyword in context_keywords:

            if keyword in question_lower:
                return True

        return False

    # ==================================================
    # GỌI RETRIEVAL
    # ==================================================

    def retrieve(self, question):

        return search_menu(
            question,
            k=3
        )

    # ==================================================
    # XỬ LÝ CÂU HỎI
    # ==================================================

    def process_question(self, question):

        question = question.strip()

        # ----------------------------------------------
        # TRƯỜNG HỢP 1:
        # CÂU HỎI PHỤ THUỘC MÓN TRƯỚC
        # ----------------------------------------------

        if self.is_context_question(question):

            if self.last_dish is not None:

                dish_name = self.last_dish["dish_name"]

                # Ghép món trước vào câu hỏi
                enriched_question = (
                    f"{dish_name} {question}"
                )

                results = self.retrieve(
                    enriched_question
                )

            else:

                # Chưa có món trước
                results = self.retrieve(
                    question
                )

        # ----------------------------------------------
        # TRƯỜNG HỢP 2:
        # CÂU HỎI BÌNH THƯỜNG / MÓN MỚI
        # ----------------------------------------------

        else:

            results = self.retrieve(
                question
            )

        # ----------------------------------------------
        # KHÔNG TÌM THẤY
        # ----------------------------------------------

        if not results:

            self.memory.add_user_message(
                question
            )

            return {
                "question": question,
                "results": [],
                "last_dish": self.last_dish
            }

        # ----------------------------------------------
        # LẤY KẾT QUẢ TỐT NHẤT
        # ----------------------------------------------

        best_result = results[0]

        metadata = best_result["metadata"]

        # ----------------------------------------------
        # CẬP NHẬT MÓN HIỆN TẠI
        # ----------------------------------------------

        self.last_dish = {

            "dish_code":
                metadata.get("dish_code"),

            "dish_name":
                metadata.get("dish_name"),

            "restaurant":
                metadata.get("restaurant"),

            "price":
                metadata.get("price")
        }

        # ----------------------------------------------
        # LƯU CÂU HỎI
        # ----------------------------------------------

        self.memory.add_user_message(
            question
        )

        # ----------------------------------------------
        # TRẢ KẾT QUẢ
        # ----------------------------------------------

        return {
            "question": question,
            "results": results,
            "last_dish": self.last_dish,
            "history": self.memory.get_history()
        }

    # ==================================================
    # LƯU CÂU TRẢ LỜI CỦA AI
    # ==================================================

    def add_ai_response(self, answer):

        self.memory.add_ai_message(
            answer
        )

    # ==================================================
    # LẤY LỊCH SỬ
    # ==================================================

    def get_history(self):

        return self.memory.get_history()

    # ==================================================
    # XÓA HỘI THOẠI
    # ==================================================

    def clear(self):

        self.memory.clear()

        self.last_dish = None