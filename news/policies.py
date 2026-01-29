"""
Centralized policy checks for article workflows.
"""
from django.contrib.auth import get_user_model
from .models import Article

User = get_user_model()

def same_publisher(user: User, article: Article) -> bool:
    # With unrestricted editor approval, this helper is no longer required for gating,
    # but keep it available for any UI hints that might still use it.
    if not article.publisher_id:
        return False
    return user.affiliated_publishers.filter(pk=article.publisher_id).exists()

def can_editor_approve(user: User, article: Article) -> bool:
    if not user.is_authenticated:
        return False
    # Allow any editor or superuser to approve any not-yet-approved article (including independent)
    return (user.is_superuser or user.role == 'editor') and not article.is_approved

def can_author_publish_independent(user: User, article: Article) -> bool:
    if not user.is_authenticated:
        return False
    return (
        user.role == 'journalist'
        and user.id == article.author_id
        and article.publisher_id is None
        and not article.is_approved
    )
