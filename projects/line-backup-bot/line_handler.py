"""LINE Webhook 事件處理：接收群組訊息，下載媒體檔案並備份至 Google Drive。"""

import logging
from datetime import datetime

from linebot.v3.messaging import MessagingApi, ApiClient, Configuration
from linebot.v3.messaging.models import (
    ReplyMessageRequest,
    TextMessage,
)
from linebot.v3.webhooks import (
    MessageEvent,
    ImageMessageContent,
    VideoMessageContent,
    AudioMessageContent,
    FileMessageContent,
    JoinEvent,
)

import config
import drive_service
import sheets_service

logger = logging.getLogger(__name__)

api_config = Configuration(access_token=config.LINE_CHANNEL_ACCESS_TOKEN)
api_client = ApiClient(api_config)
messaging_api = MessagingApi(api_client)

# 媒體類型對應設定
MEDIA_TYPES = {
    ImageMessageContent: {"type_name": "圖片", "ext": ".jpg", "mime": "image/jpeg"},
    VideoMessageContent: {"type_name": "影片", "ext": ".mp4", "mime": "video/mp4"},
    AudioMessageContent: {"type_name": "音訊", "ext": ".m4a", "mime": "audio/m4a"},
}


def _get_group_name(event: MessageEvent) -> str:
    """取得群組名稱，無法取得時使用群組 ID。"""
    source = event.source
    if source.type == "group":
        try:
            summary = messaging_api.get_group_summary(source.group_id)
            return summary.group_name
        except Exception:
            return source.group_id
    if source.type == "room":
        return f"room_{source.room_id}"
    return "personal"


def _get_sender_name(event: MessageEvent) -> str:
    """取得傳送者顯示名稱。"""
    source = event.source
    try:
        if source.type == "group":
            profile = messaging_api.get_group_member_profile(
                source.group_id, source.user_id
            )
        elif source.type == "room":
            profile = messaging_api.get_room_member_profile(
                source.room_id, source.user_id
            )
        else:
            profile = messaging_api.get_profile(source.user_id)
        return profile.display_name
    except Exception:
        return "未知使用者"


def _download_content(message_id: str) -> bytes:
    """從 LINE 伺服器下載媒體內容。"""
    response = messaging_api.get_message_content(message_id)
    return response



def _generate_filename(type_name: str, ext: str, sender: str) -> str:
    """產生包含時間戳的檔名。"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{type_name}_{sender}_{ts}{ext}"


def handle_media_message(event: MessageEvent) -> None:
    """處理圖片/影片/音訊訊息。"""
    message = event.message
    msg_type = type(message)

    if msg_type not in MEDIA_TYPES:
        return

    info = MEDIA_TYPES[msg_type]
    group_name = _get_group_name(event)
    sender = _get_sender_name(event)

    logger.info("收到 %s 來自 %s (%s)", info["type_name"], sender, group_name)

    content = _download_content(message.id)
    filename = _generate_filename(info["type_name"], info["ext"], sender)

    result = drive_service.upload_file(content, filename, info["mime"], group_name)

    sheets_service.append_record(
        group_name=group_name,
        sender_name=sender,
        file_type=info["type_name"],
        filename=filename,
        drive_link=result.get("webViewLink", ""),
    )


def handle_file_message(event: MessageEvent) -> None:
    """處理檔案訊息（PDF、Word 等）。"""
    message = event.message
    if not isinstance(message, FileMessageContent):
        return

    group_name = _get_group_name(event)
    sender = _get_sender_name(event)
    filename = message.file_name
    # LINE 不提供檔案 mime type，使用通用類型
    mime_type = "application/octet-stream"

    logger.info("收到檔案 %s 來自 %s (%s)", filename, sender, group_name)

    content = _download_content(message.id)
    result = drive_service.upload_file(content, filename, mime_type, group_name)

    sheets_service.append_record(
        group_name=group_name,
        sender_name=sender,
        file_type="檔案",
        filename=filename,
        drive_link=result.get("webViewLink", ""),
    )


def handle_join(event: JoinEvent, reply_token: str) -> None:
    """機器人加入群組時發送歡迎訊息。"""
    messaging_api.reply_message(
        ReplyMessageRequest(
            reply_token=reply_token,
            messages=[
                TextMessage(
                    text=(
                        "📦 備份小幫手已上線！\n\n"
                        "從現在起，群組內的圖片、影片、檔案都會自動備份到 Google Drive。\n"
                        "📁 依群組 / 月份分類\n"
                        "📊 Google 試算表索引可搜尋\n\n"
                        "⚠️ 請確認群組已開啟「自動加入」，我才能正常運作喔！"
                    )
                )
            ],
        )
    )
