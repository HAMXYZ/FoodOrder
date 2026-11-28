import re

from langchain_community.document_loaders import PyPDFLoader
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document


# ============================================================
# 1. CẤU HÌNH
# ============================================================

PDF_PATH = "data/menu.pdf"

COLLECTION_NAME = "menu_restaurants"

CHROMA_PATH = "chroma_db"


# ============================================================
# 2. ĐỌC PDF
# ============================================================

loader = PyPDFLoader(PDF_PATH)

pages = loader.load()

print("So trang doc duoc:", len(pages))


# ============================================================
# 3. EMBEDDING
# ============================================================

embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)


# ============================================================
# 4. REGEX
# ============================================================

code_pattern = re.compile(
    r"(?<![A-Za-z0-9-])(?:[A-Z]{2,3}|4P)-\d{2}\b"
)

price_pattern = re.compile(
    r"\b\d{1,3}(?:,\d{3})+\b"
)


# ============================================================
# 5. HÀM XÁC ĐỊNH TÊN MÓN
# ============================================================

def extract_dish_name(content):
    """
    Lấy tên món ở đầu phần 'Thông tin món'.

    Ví dụ:

    Phở Tái Nạm Thịt bò tái mềm...
    ->
    Phở Tái Nạm

    Nem Hải Sản Nem vuông lớn...
    ->
    Nem Hải Sản

    Combo Obama 1 Bún chả đặc biệt...
    ->
    Combo Obama
    """

    content = content.strip()

    if not content:
        return ""


    # --------------------------------------------------------
    # Các từ thường báo hiệu phần mô tả bắt đầu
    # --------------------------------------------------------

    description_starters = [
        "Thịt ",
        "Phần ",
        "Kết hợp ",
        "Gồm ",
        "Được ",
        "Kèm ",
        "Bánh ",
        "Nước ",
        "Nem vuông ",
        "Pizza ",
        "Espresso ",
        "Bột ",
        "Cơm ",
        "Bún ",
        "Cháo ",
        "Cá ",
        "Đậu ",
        "Rau ",
        "Cà phê ",
        "Sữa ",
        "Trà ",
        "Bia ",
        "Nhiều ",
        "Các ",
        "Hộp ",
        "10 ",
        "1 "
    ]


    # --------------------------------------------------------
    # Tìm vị trí bắt đầu phần mô tả
    # --------------------------------------------------------

    positions = []

    for starter in description_starters:

        # Tìm starter nhưng không tìm ở vị trí 0
        position = content.find(starter)

        if position > 0:
            positions.append(position)


    # --------------------------------------------------------
    # Nếu tìm thấy phần mô tả
    # --------------------------------------------------------

    if positions:

        first_position = min(positions)

        dish_name = content[:first_position].strip()

        if len(dish_name) >= 2:
            return dish_name


    # --------------------------------------------------------
    # Nếu không nhận diện được
    # lấy khoảng 1-6 từ đầu
    # --------------------------------------------------------

    words = content.split()

    if len(words) <= 6:
        return content

    return " ".join(words[:5])


# ============================================================
# 6. TẠO DOCUMENT
# ============================================================

documents = []


for page_index, page in enumerate(pages):

    text = page.page_content


    # --------------------------------------------------------
    # Làm sạch khoảng trắng
    # --------------------------------------------------------

    text = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    text = re.sub(
        r"\n+",
        "\n",
        text
    )


    # --------------------------------------------------------
    # Lấy tên nhà hàng
    # --------------------------------------------------------

    restaurant_match = re.search(
        r"^\d+\.\s+(.+)$",
        text,
        re.MULTILINE
    )

    restaurant = ""

    if restaurant_match:
        restaurant = restaurant_match.group(1).strip()


    # --------------------------------------------------------
    # Lấy địa chỉ
    # --------------------------------------------------------

    address_match = re.search(
        r"Địa chỉ:\s*(.+)",
        text
    )

    address = ""

    if address_match:
        address = address_match.group(1).strip()


    # --------------------------------------------------------
    # Lấy giờ hoạt động
    # --------------------------------------------------------

    hours_match = re.search(
        r"Giờ hoạt động:\s*(.+)",
        text
    )

    hours = ""

    if hours_match:
        hours = hours_match.group(1).strip()


    # --------------------------------------------------------
    # Tìm tất cả mã món
    # --------------------------------------------------------

    matches = list(
        code_pattern.finditer(text)
    )

    print(
        f"Trang {page_index + 1}: {len(matches)} ma mon"
    )


    # ========================================================
    # 7. TÁCH TỪNG MÓN
    # ========================================================

    for i, match in enumerate(matches):

        dish_code = match.group(0)

        start = match.start()


        # Vị trí kết thúc món hiện tại
        if i + 1 < len(matches):

            end = matches[i + 1].start()

        else:

            end = len(text)


        block = text[start:end].strip()


        # ----------------------------------------------------
        # Xóa phần footer của PDF
        # ----------------------------------------------------

        block = re.sub(
            r"Dữ liệu Huấn luyện Chatbot RAG.*$",
            "",
            block,
            flags=re.IGNORECASE | re.DOTALL
        ).strip()


        # ----------------------------------------------------
        # Tìm giá
        # ----------------------------------------------------

        price_matches = list(
            price_pattern.finditer(block)
        )

        if not price_matches:

            print(
                "Khong tim thay gia:",
                dish_code
            )

            continue


        price_match = price_matches[-1]

        price = price_match.group(0)


        # ----------------------------------------------------
        # Lấy nội dung sau mã món
        # ----------------------------------------------------

        content_before_price = block[
            len(dish_code):price_match.start()
        ].strip()


        # ----------------------------------------------------
        # Xóa tên nhóm món nếu có
        # ----------------------------------------------------

        content_before_price = re.sub(
            r"\b(?:I|II|III|IV)\.\s+[^\n]+",
            "",
            content_before_price
        ).strip()


        # ----------------------------------------------------
        # Tách tên món
        # ----------------------------------------------------

        dish_name = extract_dish_name(
            content_before_price
        )


        # ----------------------------------------------------
        # Tạo nội dung
        # ----------------------------------------------------

        content = f"""
Nhà hàng: {restaurant}

Địa chỉ: {address}

Giờ hoạt động: {hours}

Mã món: {dish_code}

Tên món: {dish_name}

Thông tin món:
{content_before_price}

Giá: {price} VNĐ
""".strip()


        # ----------------------------------------------------
        # Metadata
        # ----------------------------------------------------

        metadata = {

            "restaurant": restaurant,

            "address": address,

            "hours": hours,

            "dish_code": dish_code,

            "dish_name": dish_name,

            "price": price,

            "page": page_index + 1
        }


        # ----------------------------------------------------
        # Tạo Document
        # ----------------------------------------------------

        documents.append(

            Document(

                page_content=content,

                metadata=metadata

            )

        )


# ============================================================
# 8. KIỂM TRA SỐ MÓN
# ============================================================

print()

print(
    "========================================"
)

print(
    "So mon parse duoc:",
    len(documents)
)

print(
    "========================================"
)


# ============================================================
# 9. IN THỬ 10 MÓN ĐẦU
# ============================================================

for i, doc in enumerate(
    documents[:10],
    start=1
):

    print()

    print(
        f"===== MON {i} ====="
    )

    print(
        "Ma mon:",
        doc.metadata["dish_code"]
    )

    print(
        "Ten mon:",
        doc.metadata["dish_name"]
    )

    print(
        "Gia:",
        doc.metadata["price"]
    )


# ============================================================
# 10. PHẢI ĐỦ 100 MÓN
# ============================================================

if len(documents) != 100:

    print()

    print(
        "LOI: So mon parse duoc khong phai 100."
    )

    print(
        "Chua tao Vector Database."
    )

    raise SystemExit


# ============================================================
# 11. XÓA VECTOR DB CŨ
# ============================================================

try:

    old_db = Chroma(

        collection_name=COLLECTION_NAME,

        persist_directory=CHROMA_PATH,

        embedding_function=embeddings
    )


    old_count = old_db._collection.count()


    print()

    print(
        "So vector cu:",
        old_count
    )


    old_db.delete_collection()


    print(
        "Da xoa collection cu"
    )


except Exception:

    print(
        "Khong co collection cu."
    )


# ============================================================
# 12. TẠO VECTOR DB MỚI
# ============================================================

vector_db = Chroma.from_documents(

    documents=documents,

    embedding=embeddings,

    collection_name=COLLECTION_NAME,

    persist_directory=CHROMA_PATH
)


# ============================================================
# 13. KIỂM TRA
# ============================================================

new_count = vector_db._collection.count()


print()

print(
    "So vector moi:",
    new_count
)


print()

print(
    "========================================"
)

print(
    "TAO VECTOR DATABASE THANH CONG!"
)

print(
    "========================================"
)