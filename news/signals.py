"""
Django signals for automated actions when articles are approved.
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.mail import send_mass_mail
from django.utils import timezone
from django.conf import settings
from .models import Article, CustomUser


@receiver(pre_save, sender=Article)
def track_approval_status(sender, instance, **kwargs):
    """Track when an article's approval status changes."""
    if instance.pk:
        try:
            old_instance = Article.objects.get(pk=instance.pk)
            instance._approval_changed = (
                not old_instance.is_approved and instance.is_approved
            )
        except Article.DoesNotExist:
            instance._approval_changed = False
    else:
        instance._approval_changed = False


@receiver(post_save, sender=Article)
def article_approved_actions(sender, instance, created, **kwargs):
    """
    Trigger automated actions when an article is approved:
    1. Send emails to subscribers
    2. Post to X (Twitter)
    """
    # Check if approval status just changed to True
    if hasattr(instance, '_approval_changed') and instance._approval_changed:
        # Update approval timestamp
        if not instance.approved_at:
            instance.approved_at = timezone.now()
            instance.published_at = timezone.now()
            Article.objects.filter(pk=instance.pk).update(
                approved_at=instance.approved_at,
                published_at=instance.published_at
            )
        
        # Send emails to subscribers
        send_article_to_subscribers(instance)
        
        # Post to X (Twitter)
        post_article_to_twitter(instance)


def send_article_to_subscribers(article):
    """
    Send email notification to all subscribers of the article's publisher or journalist.
    """
    subscribers = set()
    
    # Get subscribers of the publisher
    if article.publisher:
        publisher_subscribers = CustomUser.objects.filter(
            role='reader',
            subscribed_publishers=article.publisher
        )
        subscribers.update(publisher_subscribers)
    
    # Get subscribers of the journalist
    journalist_subscribers = CustomUser.objects.filter(
        role='reader',
        subscribed_journalists=article.author
    )
    subscribers.update(journalist_subscribers)
    
    if not subscribers:
        return
    
    # Prepare email content
    subject = f"New Article Published: {article.title}"
    
    # Create article URL (adjust domain as needed)
    article_url = f"{settings.ALLOWED_HOSTS[0]}/articles/{article.id}/"
    
    message_template = f"""
Hello,

A new article has been published that you might be interested in:

Title: {article.title}
Author: {article.author.get_full_name() or article.author.username}
Publisher: {article.publisher.name if article.publisher else 'Independent'}

Summary:
{article.summary or article.content[:200] + '...'}

Read the full article at: {article_url}

Best regards,
News Application Team
    """
    
    # Create mass email list
    emails = []
    for subscriber in subscribers:
        if subscriber.email:
            emails.append((
                subject,
                message_template,
                settings.DEFAULT_FROM_EMAIL,
                [subscriber.email]
            ))
    
    # Send emails
    if emails:
        try:
            send_mass_mail(emails, fail_silently=False)
            print(f"[v0] Sent article notification to {len(emails)} subscribers")
        except Exception as e:
            print(f"[v0] Error sending emails: {str(e)}")


def post_article_to_twitter(article):
    """
    Post article announcement to X (Twitter) using Tweepy Client with User Context.
    Requires API key/secret and access token/secret.
    """
    # Validate credentials for user-context posting
    api_key = getattr(settings, 'TWITTER_API_KEY', '')
    api_secret = getattr(settings, 'TWITTER_API_SECRET', '')
    access_token = getattr(settings, 'TWITTER_ACCESS_TOKEN', '')
    access_token_secret = getattr(settings, 'TWITTER_ACCESS_TOKEN_SECRET', '')

    if not (api_key and api_secret and access_token and access_token_secret):
        print("[v0] Twitter user-context credentials not fully configured. Skipping tweet.")
        return

    # Prepare tweet content (max 280 characters)
    tweet_text = f"📰 New Article: {article.title}\n\n"

    if article.summary:
        remaining_chars = 280 - len(tweet_text) - 30  # Reserve for URL
        summary = article.summary[:remaining_chars] + "..." if len(article.summary) > remaining_chars else article.summary
        tweet_text += summary + "\n\n"

    article_url = f"{settings.ALLOWED_HOSTS[0]}/articles/{article.id}/"
    tweet_text += f"Read more: {article_url}"

    if len(tweet_text) > 280:
        tweet_text = tweet_text[:277] + "..."

    try:
        # Lazy import to avoid hard dependency if Tweepy isn't installed yet
        import tweepy
        client = tweepy.Client(
            consumer_key=api_key,
            consumer_secret=api_secret,
            access_token=access_token,
            access_token_secret=access_token_secret,
        )
        resp = client.create_tweet(text=tweet_text)
        if getattr(resp, 'data', None) and 'id' in resp.data:
            print(f"[v0] Successfully posted article to Twitter (tweet id: {resp.data['id']})")
            return
        else:
            print("[v0] Tweet posted but unexpected response format.")
            return
    except ImportError:
        # Fall back to raw OAuth 1.0a request without enforcing Tweepy
        _post_to_twitter_via_requests(tweet_text, api_key, api_secret, access_token, access_token_secret)
    except Exception as e:
        print(f"[v0] Error posting to Twitter via Tweepy: {str(e)}. Falling back to raw requests...")
        _post_to_twitter_via_requests(tweet_text, api_key, api_secret, access_token, access_token_secret)


def _post_to_twitter_via_requests(text, api_key, api_secret, access_token, access_token_secret):
    """
    Minimal fallback using OAuth 1.0a to call Twitter v1.1 statuses/update endpoint via requests.
    Avoids hard dependency on Tweepy. Requires user-context tokens (access_token/secret).
    """
    import time, random, hmac, hashlib, base64
    from urllib.parse import quote, urlencode
    import requests

    url = "https://api.twitter.com/1.1/statuses/update.json"

    def percent_encode(s: str) -> str:
        return quote(s, safe='~-._')

    oauth_params = {
        'oauth_consumer_key': api_key,
        'oauth_nonce': base64.urlsafe_b64encode(hashlib.sha1(str(random.random()).encode()).digest()).decode().rstrip('='),
        'oauth_signature_method': 'HMAC-SHA1',
        'oauth_timestamp': str(int(time.time())),
        'oauth_token': access_token,
        'oauth_version': '1.0',
    }

    # Request parameters
    params = {'status': text}

    # Signature base string
    all_params = {**oauth_params, **params}
    param_str = '&'.join(f"{percent_encode(k)}={percent_encode(str(all_params[k]))}" for k in sorted(all_params))
    base_elems = [
        'POST',
        percent_encode(url),
        percent_encode(param_str),
    ]
    base_str = '&'.join(base_elems)

    signing_key = f"{percent_encode(api_secret)}&{percent_encode(access_token_secret)}"
    signature = hmac.new(signing_key.encode(), base_str.encode(), hashlib.sha1).digest()
    oauth_signature = base64.b64encode(signature).decode()

    oauth_params['oauth_signature'] = oauth_signature

    auth_header = 'OAuth ' + ', '.join([f'{percent_encode(k)}="{percent_encode(v)}"' for k, v in oauth_params.items()])

    headers = {
        'Authorization': auth_header,
        'Content-Type': 'application/x-www-form-urlencoded'
    }

    try:
        resp = requests.post(url, headers=headers, data=urlencode(params))
        if resp.status_code in (200, 201):
            print("[v0] Successfully posted article to Twitter via raw requests.")
        else:
            print(f"[v0] Twitter API error via raw requests: {resp.status_code} - {resp.text}")
    except Exception as e:
        print(f"[v0] Error posting to Twitter via raw requests: {str(e)}")
