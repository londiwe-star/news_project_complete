"""
Views for the news application.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth import login, authenticate, logout
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Q
from django.utils import timezone
from .models import Article, Publisher, CustomUser, Newsletter
from .forms import (
    CustomUserCreationForm, ArticleForm, 
    LoginForm, ArticleApprovalForm, PublisherForm, NewsletterForm
)
from . import policies


def home_view(request):
    """Home page showing approved articles."""
    articles = Article.objects.filter(is_approved=True).select_related(
        'author', 'publisher'
    )[:10]
    
    context = {
        'articles': articles,
    }
    return render(request, 'news/home.html', context)


def register_view(request):
    """User registration view."""
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Account created successfully for {user.username}!')
            login(request, user)
            return redirect('home')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'news/register.html', {'form': form})


def login_view(request):
    """User login view."""
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.username}!')
                return redirect('home')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    
    return render(request, 'news/login.html', {'form': form})


@login_required
def logout_view(request):
    """User logout view.
    GET -> render confirmation form (to submit POST)
    POST -> perform logout and redirect
    """
    if request.method == 'POST':
        logout(request)
        messages.success(request, 'You have been logged out successfully.')
        return redirect('login')
    # For GET, render a simple confirmation page with a POST form
    return render(request, 'news/logout_confirm.html')


@login_required
def article_list_view(request):
    """List all approved articles."""
    articles = Article.objects.filter(is_approved=True).select_related(
        'author', 'publisher'
    ).order_by('-published_at')
    
    context = {
        'articles': articles,
    }
    return render(request, 'news/article_list.html', context)


@login_required
def article_detail_view(request, pk):
    """View a single article."""
    article = get_object_or_404(Article, pk=pk)
    
    # Allow author, editors, and staff to view pending articles; block others
    if not article.is_approved:
        allow_pending = False
        if request.user.is_authenticated:
            if request.user.is_staff:
                allow_pending = True
            elif article.author_id == request.user.id:
                allow_pending = True
            elif request.user.role == 'editor' or request.user.is_superuser:
                allow_pending = True
        if not allow_pending:
            messages.error(request, 'This article is not available.')
            return redirect('article_list')
    
    can_moderate = False
    if request.user.is_authenticated and (request.user.role == 'editor' or request.user.is_superuser):
        try:
            can_moderate = policies.can_editor_approve(request.user, article)
        except Exception:
            can_moderate = False
    context = {
        'article': article,
        'can_moderate': can_moderate,
        'is_pending': not article.is_approved,
    }
    return render(request, 'news/article_detail.html', context)


@login_required
@permission_required('news.add_article', raise_exception=True)
def article_create_view(request):
    """Create a new article (journalists only)."""
    if request.user.role != 'journalist':
        messages.error(request, 'Only journalists can create articles.')
        return redirect('home')
    
    if request.method == 'POST':
        form = ArticleForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            article = form.save(commit=False)
            article.author = request.user
            article.save()
            # Auto-assign affiliation on first valid publisher selection
            if article.publisher_id and not request.user.affiliated_publishers.filter(pk=article.publisher_id).exists():
                request.user.affiliated_publishers.add(article.publisher)
            messages.success(request, 'Article created successfully! Awaiting approval.')
            return redirect('journalist_dashboard')
    else:
        form = ArticleForm(user=request.user)
    
    no_affiliations = False
    if request.user.role == 'journalist':
        no_affiliations = not request.user.affiliated_publishers.exists()
    
    return render(request, 'news/article_form.html', {'form': form, 'action': 'Create', 'no_affiliations': no_affiliations})


@login_required
@permission_required('news.change_article', raise_exception=True)
def article_update_view(request, pk):
    """Update an existing article."""
    article = get_object_or_404(Article, pk=pk)
    
    # Only author or editors can update
    if request.user.role == 'journalist' and article.author != request.user:
        messages.error(request, 'You can only edit your own articles.')
        return redirect('article_detail', pk=pk)
    
    if request.method == 'POST':
        form = ArticleForm(request.POST, request.FILES, instance=article, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Article updated successfully!')
            return redirect('article_detail', pk=pk)
    else:
        form = ArticleForm(instance=article, user=request.user)
    
    return render(request, 'news/article_form.html', {
        'form': form,
        'action': 'Update',
        'article': article
    })


@login_required
@permission_required('news.delete_article', raise_exception=True)
def article_delete_view(request, pk):
    """Delete an article."""
    article = get_object_or_404(Article, pk=pk)
    
    # Only author or editors can delete
    if request.user.role == 'journalist' and article.author != request.user:
        messages.error(request, 'You can only delete your own articles.')
        return redirect('article_detail', pk=pk)
    
    if request.method == 'POST':
        article.delete()
        messages.success(request, 'Article deleted successfully!')
        return redirect('article_list')
    
    return render(request, 'news/article_confirm_delete.html', {'article': article})


@login_required
def journalist_dashboard_view(request):
    """Dashboard for journalists to manage their articles."""
    if request.user.role != 'journalist':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    articles = Article.objects.filter(author=request.user).order_by('-created_at')
    
    context = {
        'articles': articles,
    }
    return render(request, 'news/journalist_dashboard.html', context)


@login_required
def editor_dashboard_view(request):
    """Dashboard for editors to review and approve articles."""
    if request.user.role != 'editor':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    # Unrestricted: show all articles to editors
    pending_articles = Article.objects.filter(
        is_approved=False
    ).select_related('author', 'publisher').order_by('-created_at')
    approved_articles = Article.objects.filter(
        is_approved=True
    ).select_related('author', 'publisher').order_by('-approved_at')[:10]
    
    # Compute which pending articles current user can approve to drive UI state
    approvable_ids = set()
    for a in pending_articles:
        try:
            if policies.can_editor_approve(request.user, a):
                approvable_ids.add(a.id)
        except Exception:
            pass
    context = {
        'pending_articles': pending_articles,
        'approved_articles': approved_articles,
        'approvable_ids': approvable_ids,
    }
    return render(request, 'news/editor_dashboard.html', context)


@login_required
@permission_required('news.approve_article', raise_exception=True)
def article_approve_view(request, pk):
    """Approve an article (editors only)."""
    if request.user.role != 'editor':
        messages.error(request, 'Only editors can approve articles.')
        return redirect('home')
    
    article = get_object_or_404(Article, pk=pk)
    # Any editor can approve any not-yet-approved article
    if not policies.can_editor_approve(request.user, article):
        messages.error(request, 'You are not allowed to approve this article.')
        return redirect('editor_dashboard')
    
    if request.method == 'POST':
        form = ArticleApprovalForm(request.POST, instance=article)
        if form.is_valid():
            article = form.save(commit=False)
            if article.is_approved:
                article.approved_by = request.user
                article.approved_at = timezone.now()
                article.published_at = timezone.now()
            article.save()
            
            if article.is_approved:
                messages.success(request, 'Article approved and published!')
            else:
                messages.success(request, 'Article status updated.')
            
            return redirect('editor_dashboard')
    else:
        form = ArticleApprovalForm(instance=article)
    
    context = {
        'form': form,
        'article': article,
    }
    return render(request, 'news/article_approve.html', context)


@login_required
@permission_required('news.change_article', raise_exception=True)
@require_POST
def article_publish_view(request, pk):
    """Allow independent journalists to self-publish their own articles."""
    article = get_object_or_404(Article, pk=pk)
    if not policies.can_author_publish_independent(request.user, article):
        messages.error(request, 'You are not allowed to publish this article.')
        return redirect('journalist_dashboard')

    # Self-publish: mark approved and set timestamps
    article.is_approved = True
    article.approved_by = None
    now = timezone.now()
    if not article.approved_at:
        article.approved_at = now
    if not article.published_at:
        article.published_at = now
    article.save()

    messages.success(request, 'Article published successfully!')
    return redirect('journalist_dashboard')


@login_required
@permission_required('news.approve_article', raise_exception=True)
@require_POST
def article_moderate_view(request, pk):
    """Single-click approve or reject for editors. Reject keeps article pending."""
    article = get_object_or_404(Article, pk=pk)

    # Only editors or superusers may proceed
    if request.user.role != 'editor' and not request.user.is_superuser:
        messages.error(request, 'Access denied.')
        return redirect('home')

    action = request.POST.get('action')

    # Approve path: enforce same-publisher policy and only if currently pending
    if action == 'approve':
        if not policies.can_editor_approve(request.user, article):
            messages.error(request, 'You are not allowed to approve this article.')
            return redirect('editor_dashboard')
        if article.is_approved:
            messages.info(request, 'This article is already approved.')
            return redirect('editor_dashboard')
        article.is_approved = True
        article.approved_by = request.user
        now = timezone.now()
        article.approved_at = now
        article.published_at = now
        article.save()
        messages.success(request, 'Article approved and published.')
        return redirect('editor_dashboard')

    # Reject path: simply ensure it's pending; do not toggle back from approved
    if action == 'reject':
        if article.is_approved:
            messages.error(request, 'Approved articles cannot be rejected.')
            return redirect('editor_dashboard')
        # Optionally, could set a rejection reason/status field; for now, keep pending
        messages.info(request, 'Article remains pending. Rejection recorded.')
        return redirect('editor_dashboard')

    messages.error(request, 'Invalid action.')
    return redirect('editor_dashboard')


@login_required
def editor_manage_users_view(request):
    """Allow editors/superusers to assign roles to existing users."""
    if not (request.user.role == 'editor' or request.user.is_superuser):
        messages.error(request, 'Access denied.')
        return redirect('home')

    users = CustomUser.objects.all().prefetch_related('affiliated_publishers').order_by('username')

    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        target = get_object_or_404(CustomUser, pk=user_id)

        # Handle role updates
        if 'role' in request.POST:
            role = request.POST.get('role')
            if role in ['reader', 'journalist', 'editor']:
                target.role = role
                target.save()  # triggers group permission sync
                messages.success(request, f"Updated {target.username}'s role to {role}.")
            else:
                messages.error(request, 'Invalid role selection.')
            return redirect('editor_manage_users')

        # Handle affiliation add
        if request.POST.get('action') == 'add_affiliation':
            publisher_id = request.POST.get('publisher_id')
            if publisher_id:
                publisher = get_object_or_404(Publisher, pk=publisher_id)
                target.affiliated_publishers.add(publisher)
                messages.success(request, f"Added affiliation: {publisher.name} for {target.username}.")
            else:
                messages.error(request, 'Select a publisher to add.')
            return redirect('editor_manage_users')

        # Handle affiliation remove
        if request.POST.get('action') == 'remove_affiliation':
            publisher_id = request.POST.get('publisher_id')
            if publisher_id:
                publisher = get_object_or_404(Publisher, pk=publisher_id)
                target.affiliated_publishers.remove(publisher)
                messages.success(request, f"Removed affiliation: {publisher.name} for {target.username}.")
            else:
                messages.error(request, 'Invalid publisher selection.')
            return redirect('editor_manage_users')

    # Provide list of all publishers for add controls
    all_publishers = Publisher.objects.all().order_by('name')
    return render(request, 'news/editor_manage_users.html', {'users': users, 'publishers': all_publishers})


@login_required
def reader_dashboard_view(request):
    """Dashboard for readers to manage subscriptions and view articles."""
    if request.user.role != 'reader':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    # Get subscribed content
    subscribed_publisher_ids = request.user.subscribed_publishers.values_list('id', flat=True)
    subscribed_journalist_ids = request.user.subscribed_journalists.values_list('id', flat=True)
    
    # Get articles from subscriptions
    subscribed_articles = Article.objects.filter(
        Q(publisher_id__in=subscribed_publisher_ids) |
        Q(author_id__in=subscribed_journalist_ids),
        is_approved=True
    ).select_related('author', 'publisher').order_by('-published_at')[:20]
    
    context = {
        'subscribed_articles': subscribed_articles,
        'subscribed_publishers': request.user.subscribed_publishers.all(),
        'subscribed_journalists': request.user.subscribed_journalists.all(),
    }
    return render(request, 'news/reader_dashboard.html', context)


@login_required
def publisher_list_view(request):
    """List all publishers."""
    publishers = Publisher.objects.all()
    
    context = {
        'publishers': publishers,
    }
    return render(request, 'news/publisher_list.html', context)


@login_required
def publisher_detail_view(request, pk):
    """View a single publisher with their articles."""
    publisher = get_object_or_404(Publisher, pk=pk)
    articles = Article.objects.filter(
        publisher=publisher,
        is_approved=True
    ).select_related('author').order_by('-published_at')[:20]
    
    is_subscribed = False
    if request.user.is_authenticated and request.user.role == 'reader':
        is_subscribed = request.user.subscribed_publishers.filter(pk=pk).exists()
    
    context = {
        'publisher': publisher,
        'articles': articles,
        'is_subscribed': is_subscribed,
    }
    return render(request, 'news/publisher_detail.html', context)


@login_required
@permission_required('news.add_publisher', raise_exception=True)
def publisher_create_view(request):
    """Create a new publisher (editors only)."""
    if not (request.user.role == 'editor' or request.user.is_superuser):
        messages.error(request, 'Only editors can create publishers.')
        return redirect('publisher_list')

    if request.method == 'POST':
        form = PublisherForm(request.POST, request.FILES)
        if form.is_valid():
            publisher = form.save()
            messages.success(request, f'Publisher "{publisher.name}" created successfully!')
            return redirect('publisher_detail', pk=publisher.pk)
    else:
        form = PublisherForm()

    return render(request, 'news/publisher_form.html', {'form': form, 'action': 'Create'})


@login_required
@permission_required('news.change_publisher', raise_exception=True)
def publisher_update_view(request, pk):
    """Update an existing publisher (editors only)."""
    if not (request.user.role == 'editor' or request.user.is_superuser):
        messages.error(request, 'Only editors can update publishers.')
        return redirect('publisher_list')

    publisher = get_object_or_404(Publisher, pk=pk)

    if request.method == 'POST':
        form = PublisherForm(request.POST, request.FILES, instance=publisher)
        if form.is_valid():
            form.save()
            messages.success(request, f'Publisher "{publisher.name}" updated successfully!')
            return redirect('publisher_detail', pk=publisher.pk)
    else:
        form = PublisherForm(instance=publisher)

    return render(request, 'news/publisher_form.html', {'form': form, 'action': 'Update', 'publisher': publisher})


@login_required
@permission_required('news.delete_publisher', raise_exception=True)
def publisher_delete_view(request, pk):
    """Delete a publisher (editors only)."""
    if not (request.user.role == 'editor' or request.user.is_superuser):
        messages.error(request, 'Only editors can delete publishers.')
        return redirect('publisher_list')

    publisher = get_object_or_404(Publisher, pk=pk)

    if request.method == 'POST':
        publisher.delete()
        messages.success(request, 'Publisher deleted successfully!')
        return redirect('publisher_list')

    return render(request, 'news/publisher_confirm_delete.html', {'publisher': publisher})


@login_required
def toggle_publisher_subscription(request, pk):
    """Toggle subscription to a publisher."""
    if request.user.role != 'reader':
        messages.error(request, 'Only readers can subscribe to publishers.')
        return redirect('publisher_detail', pk=pk)

    publisher = get_object_or_404(Publisher, pk=pk)

    if request.user.subscribed_publishers.filter(pk=pk).exists():
        request.user.subscribed_publishers.remove(publisher)
        messages.success(request, f'Unsubscribed from {publisher.name}.')
    else:
        request.user.subscribed_publishers.add(publisher)
        messages.success(request, f'Subscribed to {publisher.name}!')

    return redirect('publisher_detail', pk=pk)


# Newsletter views
@login_required
def newsletter_list_view(request):
    """List newsletters. Journalists see their own; editors see all; readers see latest sent only."""
    if request.user.role == 'journalist':
        newsletters = Newsletter.objects.filter(author=request.user).order_by('-created_at')
    elif request.user.role == 'editor' or request.user.is_superuser:
        newsletters = Newsletter.objects.all().select_related('author', 'publisher').order_by('-created_at')
    else:
        # Readers: only see sent newsletters from subscribed publishers or subscribed journalists
        subscribed_publisher_ids = request.user.subscribed_publishers.values_list('id', flat=True)
        subscribed_journalist_ids = request.user.subscribed_journalists.values_list('id', flat=True)
        newsletters = Newsletter.objects.filter(
            is_sent=True
        ).filter(
            Q(publisher_id__in=subscribed_publisher_ids) | Q(author_id__in=subscribed_journalist_ids)
        ).select_related('author', 'publisher').order_by('-sent_at')
    return render(request, 'news/newsletter_list.html', {'newsletters': newsletters})


@login_required
def newsletter_detail_view(request, pk):
    """View a single newsletter. Readers can only view sent newsletters."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if request.user.role == 'reader':
        if not newsletter.is_sent:
            messages.error(request, 'This newsletter is not available.')
            return redirect('newsletter_list')
        # Ensure reader is subscribed to either the publisher or the journalist
        is_pub_ok = newsletter.publisher_id and request.user.subscribed_publishers.filter(pk=newsletter.publisher_id).exists()
        is_jour_ok = request.user.subscribed_journalists.filter(pk=newsletter.author_id).exists()
        if not (is_pub_ok or is_jour_ok):
            messages.error(request, 'You are not subscribed to this content.')
            return redirect('newsletter_list')
    return render(request, 'news/newsletter_detail.html', {'newsletter': newsletter})


@login_required
@permission_required('news.add_newsletter', raise_exception=True)
def newsletter_create_view(request):
    """Create a new newsletter (journalists only)."""
    if request.user.role != 'journalist':
        messages.error(request, 'Only journalists can create newsletters.')
        return redirect('home')

    if request.method == 'POST':
        form = NewsletterForm(request.POST, user=request.user)
        if form.is_valid():
            newsletter = form.save(commit=False)
            newsletter.author = request.user
            newsletter.save()
            # Auto-assign affiliation on first valid publisher selection
            if newsletter.publisher_id and not request.user.affiliated_publishers.filter(pk=newsletter.publisher_id).exists():
                request.user.affiliated_publishers.add(newsletter.publisher)
            messages.success(request, 'Newsletter created successfully!')
            return redirect('newsletter_detail', pk=newsletter.pk)
    else:
        form = NewsletterForm(user=request.user)

    return render(request, 'news/newsletter_form.html', {'form': form, 'action': 'Create'})


@login_required
@permission_required('news.change_newsletter', raise_exception=True)
def newsletter_update_view(request, pk):
    """Update an existing newsletter (author or editors)."""
    newsletter = get_object_or_404(Newsletter, pk=pk)

    if request.user.role == 'journalist' and newsletter.author != request.user:
        messages.error(request, 'You can only edit your own newsletters.')
        return redirect('newsletter_detail', pk=pk)

    if request.method == 'POST':
        form = NewsletterForm(request.POST, instance=newsletter, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Newsletter updated successfully!')
            return redirect('newsletter_detail', pk=pk)
    else:
        form = NewsletterForm(instance=newsletter, user=request.user)

    return render(request, 'news/newsletter_form.html', {'form': form, 'action': 'Update', 'newsletter': newsletter})


@login_required
@permission_required('news.delete_newsletter', raise_exception=True)
def newsletter_delete_view(request, pk):
    """Delete a newsletter (author or editors)."""
    newsletter = get_object_or_404(Newsletter, pk=pk)

    if request.user.role == 'journalist' and newsletter.author != request.user:
        messages.error(request, 'You can only delete your own newsletters.')
        return redirect('newsletter_detail', pk=pk)

    if request.method == 'POST':
        newsletter.delete()
        messages.success(request, 'Newsletter deleted successfully!')
        return redirect('newsletter_list')

    return render(request, 'news/newsletter_confirm_delete.html', {'newsletter': newsletter})


@login_required
@permission_required('news.change_newsletter', raise_exception=True)
@require_POST
def newsletter_send_view(request, pk):
    """Mark a newsletter as sent. Placeholder for actual send logic."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if request.user.role == 'journalist' and newsletter.author != request.user:
        messages.error(request, 'You are not allowed to send this newsletter.')
        return redirect('newsletter_detail', pk=pk)

    if not newsletter.is_sent:
        newsletter.is_sent = True
        newsletter.sent_at = timezone.now()
        newsletter.save()
        messages.success(request, 'Newsletter marked as sent!')
    else:
        messages.info(request, 'Newsletter was already sent.')
    return redirect('newsletter_detail', pk=pk)


@login_required
def journalist_profile_view(request, pk):
    """View a journalist's profile and articles."""
    journalist = get_object_or_404(CustomUser, pk=pk, role='journalist')
    articles = Article.objects.filter(
        author=journalist,
        is_approved=True
    ).select_related('publisher').order_by('-published_at')[:20]
    
    is_subscribed = False
    if request.user.is_authenticated and request.user.role == 'reader':
        is_subscribed = request.user.subscribed_journalists.filter(pk=pk).exists()
    
    context = {
        'journalist': journalist,
        'articles': articles,
        'is_subscribed': is_subscribed,
    }
    return render(request, 'news/journalist_profile.html', context)


@login_required
def toggle_journalist_subscription(request, pk):
    """Toggle subscription to a journalist."""
    if request.user.role != 'reader':
        messages.error(request, 'Only readers can subscribe to journalists.')
        return redirect('journalist_profile', pk=pk)
    
    journalist = get_object_or_404(CustomUser, pk=pk, role='journalist')
    
    if request.user.subscribed_journalists.filter(pk=pk).exists():
        request.user.subscribed_journalists.remove(journalist)
        messages.success(request, f'Unsubscribed from {journalist.username}.')
    else:
        request.user.subscribed_journalists.add(journalist)
        messages.success(request, f'Subscribed to {journalist.username}!')
    
    return redirect('journalist_profile', pk=pk)
