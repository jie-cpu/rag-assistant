"""File service for handling uploads and file operations"""

from pathlib import Path
from ..config import settings


class FileService:
    """Service for file operations"""
    
    @staticmethod
    def ensure_upload_dir():
        """Ensure upload directory exists"""
        settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    
    @staticmethod
    def list_files():
        """List all uploaded files"""
        FileService.ensure_upload_dir()
        return [f.name for f in settings.UPLOAD_DIR.glob("*") if f.is_file()]
    
    @staticmethod
    def delete_file(filename: str):
        """Delete a file"""
        file_path = settings.UPLOAD_DIR / filename
        if file_path.exists():
            file_path.unlink()
            return True
        return False
    
    @staticmethod
    def save_file(filename: str, content: bytes):
        """Save uploaded file"""
        FileService.ensure_upload_dir()
        file_path = settings.UPLOAD_DIR / filename
        with open(file_path, "wb") as f:
            f.write(content)
        return file_path, len(content)
