from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma


def sync_vectors():

    print("================================")
    print("      VECTOR DATABASE SYNC")
    print("================================")

    # ==========================================
    # 1. KIỂM TRA DỮ LIỆU NGUỒN
    # ==========================================

    pdf_path = Path("data/menu.pdf")

    if not pdf_path.exists():
        raise FileNotFoundError(
            "Khong tim thay data/menu.pdf"
        )

    print("\n[1] Tim thay file:", pdf_path)


    # ==========================================
    # 2. LOAD PDF
    # ==========================================

    print("\n[2] Loading PDF...")

    loader = PyPDFLoader(str(pdf_path))

    documents = loader.load()

    print(f"So trang: {len(documents)}")


    # ==========================================
    # 3. CHIA CHUNK
    # ==========================================

    print("\n[3] Text Splitting...")

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=150
    )

    chunks = text_splitter.split_documents(documents)

    print(f"So chunk: {len(chunks)}")


    # ==========================================
    # 4. EMBEDDING
    # ==========================================

    print("\n[4] Ollama Embedding...")

    embeddings = OllamaEmbeddings(
        model="nomic-embed-text"
    )

    print("Embedding model: nomic-embed-text")


    # ==========================================
    # 5. XÓA COLLECTION CŨ
    # ==========================================

    print("\n[5] Xoa Vector DB cu...")

    old_db = Chroma(
        collection_name="menu_restaurants",
        persist_directory="chroma_db",
        embedding_function=embeddings
    )

    old_count = old_db._collection.count()

    print(f"So vector cu: {old_count}")

    old_db.delete_collection()

    print("Da xoa collection cu")


    # ==========================================
    # 6. TẠO VECTOR DB MỚI
    # ==========================================

    print("\n[6] Tao Vector DB moi...")

    vector_db = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory="chroma_db",
        collection_name="menu_restaurants"
    )

    new_count = vector_db._collection.count()

    print(f"So vector moi: {new_count}")


    # ==========================================
    # 7. HOÀN THÀNH
    # ==========================================

    print("\n================================")
    print("       SYNC THANH CONG!")
    print("================================")

    print(f"Vector cu : {old_count}")
    print(f"Vector moi: {new_count}")
    print("================================")


if __name__ == "__main__":
    sync_vectors()