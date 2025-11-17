# app/routers/webhook.py
from fastapi import APIRouter, Request, HTTPException, Depends, Query, Header
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
import hmac
import hashlib
import json
import logging
from app.db import get_db
from app.config import get_settings
from app.models import Client, CommentLog
from services.meta_api import send_private_reply_mock  # yoki haqiqiy meta API funksiyangiz
from services.rules import choose_reply_for_comment

router = APIRouter(tags=["webhook"])
settings = get_settings()
logger = logging.getLogger("webhook")


def verify_signature(secret: str | None, signature_header: str | None, body: bytes) -> bool:
    """
    Facebook/Instagram webhooklar uchun HMAC tekshiruvi.
    Header: X-Hub-Signature-256: sha256=<hexdigest>
    Agar secret bo'lmasa (dev) tekshiruvni o‘tkazib yuboradi.
    """
    if not secret:
        # dev rejimida (masalan .env da bo'sh) tekshiruvni o'tkazib yuborish imkoniyati
        return True

    if not signature_header or not signature_header.startswith("sha256="):
        return False

    sent = signature_header.split("=", 1)[1].strip()
    calc = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sent, calc)


@router.get("/webhook")
async def verify(
    hub_mode: str | None = Query(None, alias="hub.mode"),
    hub_challenge: str | None = Query(None, alias="hub.challenge"),
    hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
    # fallback paramlar (qo'lda test uchun)
    mode: str | None = None,
    challenge: str | None = None,
    verify_token: str | None = None,
):
    """
    Facebook/Meta GET verify endpoint:
    App Dashboard -> Webhooks qo'shayotganda Meta bu endpointga GET yuboradi.
    Biz hub.verify_token bilan solishtirib challenge qaytaramiz.
    """
    mode_value = hub_mode or mode
    token_value = hub_verify_token or verify_token
    challenge_value = hub_challenge or challenge

    if mode_value == "subscribe" and token_value == settings.VERIFY_TOKEN:
        return PlainTextResponse(challenge_value or "")

    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhook")
async def receive(
    request: Request,
    db: Session = Depends(get_db),
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
):
    """
    POST: Facebook/IG webhook eventlarini qabul qiladi.
    - HMAC imzosini tekshiradi (agar WEBHOOK_APP_SECRET bor bo'lsa)
    - JSONni parse qiladi
    - entry -> changes ichidan comments fieldlarini ishlaydi
    - idempotentlik: bir xil comment_id qaytib kelganda o'tkazib yuboradi
    - rules bo'yicha javob tanlab (choose_reply_for_comment) mock reply jo'natadi
    """

    # 1) Imzo tekshiruvi
    body = await request.body()
    if not verify_signature(settings.WEBHOOK_APP_SECRET, x_hub_signature_256, body):
        logger.warning("Invalid webhook signature")
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 2) JSON parse
    try:
        payload = json.loads(body.decode("utf-8"))
    except Exception:
        logger.exception("Invalid JSON payload")
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # 3) entry/changes loop
    for entry in payload.get("entry", []):
        page_id = entry.get("id")
        client = db.query(Client).filter(
            Client.page_id == str(page_id),
            Client.is_active == True
        ).first()

        for change in entry.get("changes", []):
            if change.get("field") != "comments":
                continue

            val = change.get("value", {}) or {}
            comment_id = val.get("id")
            ig_media_id = (val.get("media") or {}).get("id")
            text = (val.get("text") or "")
            from_user_id = (val.get("from") or {}).get("id")

            if not comment_id:
                # comment id bo'lmasa davom etmaymiz
                continue

            # 4) Idempotency: agar allaqachon log qilingan bo'lsa o'tkazib yuborish
            if db.query(CommentLog).filter(CommentLog.ig_comment_id == str(comment_id)).first():
                logger.info("Duplicate comment received, skipping: %s", comment_id)
                continue

            # 5) Log yozish
            log = CommentLog(
                client_id=client.id if client else None,
                ig_comment_id=str(comment_id),
                ig_media_id=str(ig_media_id) if ig_media_id else None,
                from_user_id=str(from_user_id) if from_user_id else None,
                text=text
            )
            db.add(log)
            db.flush()

            # 6) Agar client yoki media topilmasa — commit va davom et
            if not client or not ig_media_id:
                db.commit()
                continue

            # 7) Qoidaga muvofiq javob tanlash
            selected = choose_reply_for_comment(db, client.id, str(ig_media_id), text)
            if not selected or not selected.comment_text and not selected.dm_text:
                db.commit()
                continue

            # 8) Hozircha MOCK: private reply jo'natish (haqiqiy API funksiyasiga almashtiring)
            try:
                # send_private_reply_mock async bo'lsa await qiling
                await send_private_reply_mock(str(comment_id), selected.comment_text or "")
                log.reply_sent = True
                log.reply_text = selected.comment_text or selected.dm_text
            except Exception:
                logger.exception("Failed to send reply for comment %s", comment_id)
                log.reply_sent = False
                log.reply_text = None

            db.commit()

    return {"status": "ok"}
