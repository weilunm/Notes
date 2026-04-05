"""LINE 備份機器人 - Flask 主程式。"""

import logging
import threading

from flask import Flask, request, abort
from linebot.v3.webhook import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.webhooks import (
    MessageEvent,
    JoinEvent,
    ImageMessageContent,
    VideoMessageContent,
    AudioMessageContent,
    FileMessageContent,
)

import config
import line_handler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
handler = WebhookHandler(config.LINE_CHANNEL_SECRET)


@app.route("/callback", methods=["POST"])
def callback():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)
    logger.info("收到 webhook 請求")

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        logger.warning("簽章驗證失敗")
        abort(400)

    return "OK"


@handler.add(MessageEvent, message=ImageMessageContent)
@handler.add(MessageEvent, message=VideoMessageContent)
@handler.add(MessageEvent, message=AudioMessageContent)
def on_media_message(event: MessageEvent):
    """收到圖片/影片/音訊 → 非同步備份。"""
    thread = threading.Thread(target=line_handler.handle_media_message, args=(event,))
    thread.start()


@handler.add(MessageEvent, message=FileMessageContent)
def on_file_message(event: MessageEvent):
    """收到檔案 → 非同步備份。"""
    thread = threading.Thread(target=line_handler.handle_file_message, args=(event,))
    thread.start()


@handler.add(JoinEvent)
def on_join(event: JoinEvent):
    """機器人加入群組 → 發送歡迎訊息。"""
    line_handler.handle_join(event, event.reply_token)


@app.route("/health", methods=["GET"])
def health():
    return "OK"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
