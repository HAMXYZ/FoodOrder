import re
import unicodedata

from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma


# ============================================================
# 1. CẤU HÌNH
# ============================================================

COLLECTION_NAME = "menu_restaurants"

CHROMA_PATH = "chroma_db"


# ============================================================
# 2. HÀM BỎ DẤU TIẾNG VIỆT
# ============================================================

def normalize_text(text):

    text = text.lower()

    text = unicodedata.normalize(
        "NFD",
        text
    )

    text = "".join(
        char
        for char in text
        if unicodedata.category(char) != "Mn"
    )

    text = text.replace(
        "đ",
        "d"
    )

    text = re.sub(
        r"[^a-z0-9\s]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return text


# ============================================================
# 3. STOPWORDS
# ============================================================

STOPWORDS = {

    "bao",
    "nhieu",
    "tien",
    "gia",
    "la",
    "gi",
    "mon",
    "nay",
    "co",
    "khong",
    "cho",
    "toi",
    "hoi",
    "ve",
    "mot",
    "cua",
    "va",
    "o",
    "nha",
    "hang"
}


# ============================================================
# 4. LẤY KEYWORD
# ============================================================

def get_keywords(question):

    normalized = normalize_text(
        question
    )

    words = normalized.split()

    keywords = []

    for word in words:

        if word in STOPWORDS:
            continue

        if len(word) <= 1:
            continue

        keywords.append(word)

    return keywords


# ============================================================
# 5. KIỂM TRA TÊN MÓN
# ============================================================

def dish_name_score(
    dish_name,
    keywords,
    normalized_question
):

    normalized_name = normalize_text(
        dish_name
    )

    if not normalized_name:
        return 0


    # --------------------------------------------------------
    # Khớp chính xác toàn bộ tên món
    # --------------------------------------------------------

    if normalized_name in normalized_question:

        return 1000


    # --------------------------------------------------------
    # Tính số keyword xuất hiện trong tên món
    # --------------------------------------------------------

    name_words = set(
        normalized_name.split()
    )

    matched = 0

    for keyword in keywords:

        if keyword in name_words:

            matched += 1


    if not keywords:

        return 0


    # --------------------------------------------------------
    # Tất cả keyword đều nằm trong tên món
    # --------------------------------------------------------

    if matched == len(keywords):

        return 800 + matched


    # --------------------------------------------------------
    # Một phần keyword nằm trong tên món
    # --------------------------------------------------------

    if matched > 0:

        return 100 + matched * 10


    return 0


# ============================================================
# 6. SCORE MÔ TẢ
# ============================================================

def description_score(
    doc,
    keywords
):

    text = normalize_text(
        doc.page_content
    )

    score = 0

    for keyword in keywords:

        if keyword in text:

            score += 1

    return score


# ============================================================
# 7. LOAD VECTOR DB
# ============================================================

embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)


vector_db = Chroma(

    collection_name=COLLECTION_NAME,

    persist_directory=CHROMA_PATH,

    embedding_function=embeddings
)


# ============================================================
# 8. LẤY TOÀN BỘ DOCUMENT
# ============================================================

data = vector_db.get(
    include=[
        "documents",
        "metadatas"
    ]
)


documents = data["documents"]

metadatas = data["metadatas"]


# ============================================================
# 9. HÀM TÌM KIẾM
# ============================================================

def search_menu(
    question,
    k=3
):

    print()

    print(
        "=" * 70
    )

    print(
        "Question:",
        question
    )


    normalized_question = normalize_text(
        question
    )

    keywords = get_keywords(
        question
    )


    print(
        "Keywords:",
        keywords
    )


    results = []


    # ========================================================
    # TÍNH ĐIỂM CHO TỪNG MÓN
    # ========================================================

    for document, metadata in zip(
        documents,
        metadatas
    ):

        dish_name = metadata.get(
            "dish_name",
            ""
        )


        name_score = dish_name_score(

            dish_name,

            keywords,

            normalized_question
        )


        desc_score = description_score(

            DocumentLike(document),

            keywords
        )


        # ----------------------------------------------------
        # Tổng điểm
        # ----------------------------------------------------

        if name_score > 0:

            total_score = (
                name_score
                + desc_score
            )

        else:

            total_score = desc_score


        results.append({

            "score": total_score,

            "name_score": name_score,

            "description_score": desc_score,

            "document": document,

            "metadata": metadata
        })


    # ========================================================
    # SẮP XẾP
    # ========================================================

    results.sort(

        key=lambda x: x["score"],

        reverse=True
    )


    # ========================================================
    # KIỂM TRA CÓ KHỚP TÊN MÓN KHÔNG
    # ========================================================

    exact_name_results = [

        result

        for result in results

        if result["name_score"] >= 1000
    ]


    if exact_name_results:

        print(
            "Tìm thấy bằng EXACT DISH NAME."
        )

        results = exact_name_results[:k]

    else:

        keyword_results = [

            result

            for result in results

            if result["score"] > 0
        ]


        if keyword_results:

            print(
                "Tìm thấy bằng DISH NAME + KEYWORD SEARCH."
            )

            results = keyword_results[:k]

        else:

            print(
                "Khong tim thay keyword."
            )

            print(
                "Fallback sang Vector Search."
            )


            vector_results = vector_db.similarity_search(

                question,

                k=k
            )


            results = []


            for doc in vector_results:

                results.append({

                    "score": 0,

                    "name_score": 0,

                    "description_score": 0,

                    "document": doc.page_content,

                    "metadata": doc.metadata
                })


    # ========================================================
    # IN KẾT QUẢ
    # ========================================================

    for i, result in enumerate(
        results,
        start=1
    ):

        metadata = result["metadata"]

        print()

        print(
            f"--- KẾT QUẢ {i} ---"
        )

        print(
            "Score:",
            result["score"]
        )

        print(
            "Name Score:",
            result["name_score"]
        )

        print(
            "Description Score:",
            result["description_score"]
        )

        print(
            "Nhà hàng:",
            metadata.get(
                "restaurant",
                ""
            )
        )

        print(
            "Mã món:",
            metadata.get(
                "dish_code",
                ""
            )
        )

        print(
            "Tên món:",
            metadata.get(
                "dish_name",
                ""
            )
        )

        print(
            "Giá:",
            metadata.get(
                "price",
                ""
            )
        )

        print()

        print(
            "Nội dung:"
        )

        print(
            result["document"]
        )

    print()

    print(
        "=" * 70
    )

    return results


# ============================================================
# 10. CLASS GIẢ ĐƠN GIẢN
# ============================================================

class DocumentLike:

    def __init__(
        self,
        content
    ):

        self.page_content = content


# ============================================================
# 11. TEST
# ============================================================

questions = [

    "Phở Tái Nạm bao nhiêu tiền?",

    "Phở Chín bao nhiêu tiền?",

    "Pizza Half & Half giá bao nhiêu?",

    "Nem Hải Sản giá bao nhiêu?"
]


for question in questions:

    search_menu(
        question,
        k=3
    )