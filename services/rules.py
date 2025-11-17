from dataclasses import dataclass
from sqlalchemy.orm import Session
from app.models import MediaRule

@dataclass
class SelectedReply:
    comment_text: str | None
    dm_text: str | None

def choose_reply_for_comment(db: Session, client_id: int, ig_media_id: str, text: str | None, follower_status: str = "unknown") -> SelectedReply | None:
    rule = db.query(MediaRule).filter(
        MediaRule.client_id == client_id,
        MediaRule.ig_media_id == ig_media_id,
        MediaRule.is_active == True
    ).first()
    if not rule:
        return None

    # keyword override
    kr = None
    if text:
        t = text.strip().lower()
        for k in rule.keyword_replies:
            if t == k.keyword.strip().lower():
                kr = k
                break

    # helper
    def pick(ff, nf, legacy=None):
        # follower_status: "follower" | "nonfollower" | "unknown"
        if follower_status == "follower" and ff:
            return ff
        # unknown → nonfollower branch
        if nf:
            return nf
        return legacy  # fallback to legacy/default_reply

    if kr:
        comment_text = pick(kr.comment_reply_follower, kr.comment_reply_nonfollower, kr.reply_text or rule.default_reply)
        dm_text = pick(kr.dm_template_follower, kr.dm_template_nonfollower, None)
    else:
        comment_text = pick(rule.comment_reply_follower, rule.comment_reply_nonfollower, rule.default_reply)
        dm_text = pick(rule.dm_template_follower, rule.dm_template_nonfollower, None)

    return SelectedReply(comment_text=comment_text, dm_text=dm_text)



