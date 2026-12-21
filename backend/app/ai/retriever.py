from langchain_chroma import Chroma
from app.config.settings import settings
from app.ai.embeddings import get_embeddings
from langchain_core.documents import Document

def get_vectorstore(user_id: str) -> Chroma:
    return Chroma(
        collection_name=f"user_{user_id}",
        persist_directory=settings.CHROMA_PERSIST_DIRECTORY,
        embedding_function=get_embeddings()
    )

def add_documents(user_id: str, chunks: list[Document], document_id: str):
    vectorstore = get_vectorstore(user_id)
    vectorstore.add_documents(chunks)

def search(user_id: str, query: str, k: int = 5, document_ids: list[str] | None = None) -> list[Document]:
    vectorstore = get_vectorstore(user_id)
    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}
    
    return vectorstore.similarity_search(query, k=k, filter=where_filter)

def delete_document_vectors(user_id: str, document_id: str):
    vectorstore = get_vectorstore(user_id)
    vectorstore._collection.delete(where={"document_id": document_id})
