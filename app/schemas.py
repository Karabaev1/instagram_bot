from pydantic import BaseModel, Field
from typing import List, Optional

class KeywordCreate(BaseModel):
    keyword: str
    reply_text: Optional[str] = None  # legacy
    comment_reply_follower: Optional[str] = None
    comment_reply_nonfollower: Optional[str] = None
    dm_template_follower: Optional[str] = None
    dm_template_nonfollower: Optional[str] = None

class MediaRuleCreate(BaseModel):
    client_id: int
    ig_media_id: str
    default_reply: Optional[str] = None
    comment_reply_follower: Optional[str] = None
    comment_reply_nonfollower: Optional[str] = None
    dm_template_follower: Optional[str] = None
    dm_template_nonfollower: Optional[str] = None
    keywords: List[KeywordCreate] = Field(default_factory=list)

class MediaRuleOut(BaseModel):
    id: int
    client_id: int
    ig_media_id: str
    default_reply: Optional[str]
    is_active: bool
    comment_reply_follower: Optional[str]
    comment_reply_nonfollower: Optional[str]
    dm_template_follower: Optional[str]
    dm_template_nonfollower: Optional[str]
    keywords: List[KeywordCreate]
    class Config:
        from_attributes = True

class ClientCreate(BaseModel):
    name: str
    api_key: str
    ig_user_id: Optional[str] = None
    page_id: Optional[str] = None

class ClientOut(BaseModel):
    id: int
    name: str
    api_key: str
    ig_user_id: Optional[str]
    page_id: Optional[str]
    is_active: bool
    class Config:
        from_attributes = True
