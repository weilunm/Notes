"""Google Drive 上傳服務：按群組名稱 / 年月自動建立資料夾並上傳檔案。"""

import io
import logging
from datetime import datetime

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

import config

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]

_credentials = service_account.Credentials.from_service_account_file(
    config.GOOGLE_SERVICE_ACCOUNT_FILE, scopes=SCOPES
)
drive_service = build("drive", "v3", credentials=_credentials)
sheets_service = build("sheets", "v4", credentials=_credentials)

# 快取已建立的資料夾 id，避免重複查詢
_folder_cache: dict[str, str] = {}


def _get_or_create_folder(name: str, parent_id: str) -> str:
    """在 parent_id 下取得或建立名為 name 的資料夾，回傳 folder id。"""
    cache_key = f"{parent_id}/{name}"
    if cache_key in _folder_cache:
        return _folder_cache[cache_key]

    query = (
        f"name='{name}' and '{parent_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    results = (
        drive_service.files()
        .list(q=query, spaces="drive", fields="files(id)")
        .execute()
    )
    files = results.get("files", [])

    if files:
        folder_id = files[0]["id"]
    else:
        metadata = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        }
        folder = drive_service.files().create(body=metadata, fields="id").execute()
        folder_id = folder["id"]
        logger.info("建立資料夾: %s/%s -> %s", parent_id, name, folder_id)

    _folder_cache[cache_key] = folder_id
    return folder_id


def _resolve_month_folder(group_name: str) -> str:
    """取得 根目錄/群組名稱/YYYY-MM 的資料夾 id。"""
    root = config.GOOGLE_DRIVE_FOLDER_ID
    group_folder = _get_or_create_folder(group_name, root)
    month_str = datetime.now().strftime("%Y-%m")
    return _get_or_create_folder(month_str, group_folder)


def upload_file(
    content: bytes,
    filename: str,
    mime_type: str,
    group_name: str,
) -> dict:
    """上傳檔案至 Google Drive，回傳 {id, name, webViewLink}。"""
    folder_id = _resolve_month_folder(group_name)

    media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime_type, resumable=True)
    metadata = {"name": filename, "parents": [folder_id]}

    file = (
        drive_service.files()
        .create(body=metadata, media_body=media, fields="id,name,webViewLink")
        .execute()
    )
    logger.info("上傳完成: %s -> %s", filename, file.get("id"))
    return file
