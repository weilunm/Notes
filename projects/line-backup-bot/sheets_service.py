"""Google Sheets 索引服務：每次上傳檔案後，將記錄寫入試算表方便搜尋。"""

import logging
from datetime import datetime

from drive_service import sheets_service, drive_service, _get_or_create_folder
import config

logger = logging.getLogger(__name__)

# 快取每個群組對應的 spreadsheet id
_sheet_cache: dict[str, str] = {}

HEADERS = ["時間", "群組", "傳送者", "檔案類型", "檔名", "Drive 連結"]


def _get_or_create_spreadsheet(group_name: str) -> str:
    """在群組資料夾下取得或建立索引試算表，回傳 spreadsheet id。"""
    if group_name in _sheet_cache:
        return _sheet_cache[group_name]

    group_folder = _get_or_create_folder(group_name, config.GOOGLE_DRIVE_FOLDER_ID)

    # 搜尋既有的索引試算表
    sheet_name = f"{group_name} - 備份索引"
    query = (
        f"name='{sheet_name}' and '{group_folder}' in parents "
        f"and mimeType='application/vnd.google-apps.spreadsheet' and trashed=false"
    )
    results = (
        drive_service.files()
        .list(q=query, spaces="drive", fields="files(id)")
        .execute()
    )
    files = results.get("files", [])

    if files:
        spreadsheet_id = files[0]["id"]
    else:
        # 透過 Sheets API 建立新試算表，再搬到群組資料夾
        spreadsheet_body = {"properties": {"title": sheet_name}}
        spreadsheet = (
            sheets_service.spreadsheets()
            .create(body=spreadsheet_body, fields="spreadsheetId")
            .execute()
        )
        spreadsheet_id = spreadsheet["spreadsheetId"]

        # 搬到群組資料夾
        drive_service.files().update(
            fileId=spreadsheet_id,
            addParents=group_folder,
            removeParents="root",
            fields="id,parents",
        ).execute()

        # 寫入表頭
        sheets_service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range="A1",
            valueInputOption="RAW",
            body={"values": [HEADERS]},
        ).execute()

        logger.info("建立索引試算表: %s -> %s", sheet_name, spreadsheet_id)

    _sheet_cache[group_name] = spreadsheet_id
    return spreadsheet_id


def append_record(
    group_name: str,
    sender_name: str,
    file_type: str,
    filename: str,
    drive_link: str,
) -> None:
    """在試算表末尾新增一筆備份記錄。"""
    spreadsheet_id = _get_or_create_spreadsheet(group_name)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row = [now, group_name, sender_name, file_type, filename, drive_link]

    sheets_service.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range="A:F",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [row]},
    ).execute()
    logger.info("索引記錄已寫入: %s", filename)
