"""Upload endpoints"""

import logging
from fastapi import APIRouter, UploadFile, File, HTTPException
from ...models.schemas import FileResponse
from ...services.file_service import FileService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/files", tags=["files"])


@router.post("/upload", response_model=FileResponse)
async def upload_file(file: UploadFile = File(...)):
    """Upload a document"""
    try:
        logger.info(f"Uploading file: {file.filename}")
        content = await file.read()
        logger.info(f"File size: {len(content)} bytes")
        _, size = FileService.save_file(file.filename, content)
        logger.info(f"File saved successfully: {file.filename}")
        return FileResponse(
            status="success",
            filename=file.filename,
            size=size
        )
    except Exception as e:
        logger.error(f"Upload error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("")
@router.get("/")
async def list_files():
    """List uploaded files"""
    try:
        files = FileService.list_files()
        return {"files": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{filename}")
async def delete_file(filename: str):
    """Delete a file"""
    try:
        if FileService.delete_file(filename):
            return {"status": "success", "message": f"File {filename} deleted"}
        else:
            raise HTTPException(status_code=404, detail="File not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
