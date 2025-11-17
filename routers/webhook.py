# app/routers/webhook.py

from fastapi import APIRouter, Request, HTTPException, Depends, Query, Header
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from app.db import get_db
from app.config import get_settings
from app.models import Client, CommentLog
from services.rules import choose_reply_for_comment

import hmac, hashlib, json
import logging

router = APIRouter(tags=["webhook"])
settings = get_settings()
logger = logging.getLogger("webhook")

# --- HMAC (X-Hub-Signature-256) tekshiruvi ---
def verify_signature(secret: str | None, signature_header: str | None, body: bytes) -> bool:
    """
    Facebook/IG POST webhooklari: X-Hub-Signature-256: sha256=<hexdigest>
    """
    if not secret:
        # Dev rejimida secret bo'lmasa — tekshiruvni o'tkazib yuboramiz
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    sent = signature_header.split("=", 1)[1].strip()
    calc = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sent, calc)

# --- GET: verify (hub.* + fallback nomlari) ---
@router.get("/webhook")
async def verify(
    hub_mode: str | None = Query(None, alias="hub.mode"),
    hub_challenge: str | None = Query(None, alias="hub.challenge"),
    hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
    # qo'lda test qilish uchun fallback paramlar:
    mode: str | None = None,
    challenge: str | None = None,
    verify_token: str | None = None,
):
    mode_value = hub_mode or mode
    token_value = hub_verify_token or verify_token
    challenge_value = hub_challenge or challenge

    if mode_value == "subscribe" and token_value == settings.VERIFY_TOKEN:
        return PlainTextResponse(challenge_value or "")

    raise HTTPException(status_code=403, detail="Verification failed")

# --- POST: event qabul qilish ---
@router.post("/webhook")
async def receive(
    request: Request,
    db: Session = Depends(get_db),
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
):
    # 1) Imzo tekshiruvi
    body = await request.body()
    if not verify_signature(settings.WEBHOOK_APP_SECRET, x_hub_signature_256, body):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 2) JSON parse
    try:
        payload = json.loads(body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # 3) Entry/changes loop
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
                continue

            # 4) Idempotency
            if db.query(CommentLog).filter(CommentLog.ig_comment_id == str(comment_id)).first():
                continue

            log = CommentLog(
                client_id=client.id if client else None,
                ig_comment_id=str(comment_id),
                ig_media_id=str(ig_media_id) if ig_media_id else None,
                from_user_id=str(from_user_id) if from_user_id else None,
                text=text
            )
            db.add(log)
            db.flush()

            # 5) Client/media topilmasa — nothing to do
            if not client or not ig_media_id:
                db.commit()
                continue

            # 6) Qoidaga muvofiq javob tanlash
            reply_text = choose_reply_for_comment(db, client.id, str(ig_media_id), text)
            if not reply_text:
                db.commit()
                continue

            # 7) (HOZIRCHA MOCK) Private reply jo'natish
            await send_private_reply_mock(str(comment_id), reply_text)

            log.reply_sent = True
            log.reply_text = reply_text
            db.commit()

    return {"status": "ok"}
