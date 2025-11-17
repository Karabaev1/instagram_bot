import logging
logger = logging.getLogger("meta_api")
async def send_private_reply_mock(comment_id: str, message: str):
    logger.info(f"[MOCK] Private reply to comment_id={comment_id}: {message}")
    return {"success": True}