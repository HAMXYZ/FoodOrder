import re
from langchain_community.document_loaders import PyPDFLoader

loader = PyPDFLoader("data/menu.pdf")
pages = loader.load()

total = 0

for i, page in enumerate(pages):
    codes = re.findall(r"\b[A-Z]{2}-\d{2}\b", page.page_content)

    print(f"Trang {i + 1}: {len(codes)} món")
    print(codes)

    total += len(codes)

print()
print("==============================")
print(f"TỔNG SỐ MÃ MÓN: {total}")
print("==============================")