from sqlalchemy import String, Integer, Boolean, ForeignKey, UniqueConstraint, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime
from app.db import Base



class AdminUser(Base):
    __tablename__ = "admin_users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    is_super: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class Client(Base):
    __tablename__ = "clients"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    api_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    ig_user_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    page_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    media_rules: Mapped[list["MediaRule"]] = relationship(back_populates="client")


class MediaRule(Base):
    __tablename__ = "media_rules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    ig_media_id: Mapped[str] = mapped_column(String(64), index=True)

    # DEPRECATED: default_reply (qoldiramiz, backward-compat)
    default_reply: Mapped[str] = mapped_column(Text)

    # YANGI: follower/nonfollower komment javoblari (default)
    comment_reply_follower: Mapped[str | None] = mapped_column(Text, nullable=True)
    comment_reply_nonfollower: Mapped[str | None] = mapped_column(Text, nullable=True)

    # YANGI: follower/nonfollower DM templatelari (default)
    dm_template_follower: Mapped[str | None] = mapped_column(Text, nullable=True)
    dm_template_nonfollower: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    client: Mapped[Client] = relationship(back_populates="media_rules")
    keyword_replies: Mapped[list["KeywordReply"]] = relationship(back_populates="media_rule", cascade="all, delete-orphan")

    __table_args__ = (UniqueConstraint("client_id", "ig_media_id", name="uix_client_media"),)


class KeywordReply(Base):
    __tablename__ = "keyword_replies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    media_rule_id: Mapped[int] = mapped_column(ForeignKey("media_rules.id", ondelete="CASCADE"), index=True)
    keyword: Mapped[str] = mapped_column(String(64), index=True)

    # old:
    reply_text: Mapped[str] = mapped_column(Text)

    # YANGI: follower/nonfollower bo‘yicha override
    comment_reply_follower: Mapped[str | None] = mapped_column(Text, nullable=True)
    comment_reply_nonfollower: Mapped[str | None] = mapped_column(Text, nullable=True)
    dm_template_follower: Mapped[str | None] = mapped_column(Text, nullable=True)
    dm_template_nonfollower: Mapped[str | None] = mapped_column(Text, nullable=True)

    media_rule: Mapped[MediaRule] = relationship(back_populates="keyword_replies")
    __table_args__ = (UniqueConstraint("media_rule_id", "keyword", name="uix_media_keyword"),)

class CommentLog(Base):
    __tablename__ = "comment_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id", ondelete="SET NULL"), index=True, nullable=True)
    ig_comment_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    ig_media_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    from_user_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    reply_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

