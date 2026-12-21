from fastapi import APIRouter, Depends, UploadFile, File, Query
from app.utils.dependencies import get_current_user
from app.services import document_service
from app.schemas.document import CompareRequest
from app.ai import rag_chain
from app.database.mongodb import get_database
from bson import ObjectId

router = APIRouter(prefix="/api/documents", tags=["documents"])

@router.post("/upload")
async def upload(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    return await document_service.upload_document(file, user)

@router.get("/")
async def get_all(search: str = Query(None), user: dict = Depends(get_current_user)):
    docs = await document_service.get_documents(str(user["_id"]))
    if search:
        docs = [d for d in docs if search.lower() in (d.get("original_filename") or "").lower()]
    return docs

@router.get("/stats")
async def get_stats(user: dict = Depends(get_current_user)):
    return await document_service.get_document_stats(str(user["_id"]))

@router.get("/{document_id}")
async def get_one(document_id: str, user: dict = Depends(get_current_user)):
    return await document_service.get_document(document_id, str(user["_id"]))

@router.delete("/{document_id}")
async def delete(document_id: str, user: dict = Depends(get_current_user)):
    await document_service.delete_document(document_id, str(user["_id"]))
    return {"success": True}

@router.post("/{document_id}/summarize")
async def summarize(document_id: str, user: dict = Depends(get_current_user)):
    await document_service.get_document(document_id, str(user["_id"]))
    summary = await rag_chain.summarize_document(str(user["_id"]), document_id)
    db = get_database()
    await db.documents.update_one(
        {"_id": ObjectId(document_id)},
        {"$set": {"summary": summary}}
    )
    return summary

@router.post("/compare")
async def compare(request: CompareRequest, user: dict = Depends(get_current_user)):
    for doc_id in request.document_ids:
        await document_service.get_document(doc_id, str(user["_id"]))
    comparison = await rag_chain.compare_documents(str(user["_id"]), request.document_ids)
    return comparison
