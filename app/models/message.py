import uuid
from datetime import datetime
from sqlalchemy import Text, DateTime, Uuid, ForeignKey, Boolean, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False)
    sender_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    group = relationship("Group", back_populates="messages")
    sender = relationship("User", back_populates="messages")

    # Database indexes
    __table_args__ = (
        # Fast history query: filter by group_id and order by created_at DESC
        Index("ix_messages_group_created", "group_id", created_at.desc()),
        # Date range queries
        Index("ix_messages_created_at_range", "created_at"),
        # PostgreSQL GIN index on content. Will be generated on PostgreSQL databases.
        Index("ix_messages_content_gin", "content", postgresql_using="gin"),
    )

    def __repr__(self) -> str:
        return f"<Message id={self.id} group_id={self.group_id} sender_id={self.sender_id} is_deleted={self.is_deleted}>"
