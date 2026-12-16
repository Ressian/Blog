from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from .forms import PostForm, SignupForm
from .models import BlogPost
from .render import render_article, render_hero


def post_list(request):
    """Public notes index: every post, newest first, readable without signing in."""
    posts = list(BlogPost.objects.select_related("owner").all())
    return render(
        request,
        "blogs/post_list.html",
        {
            "posts": posts,
            "featured": posts[0] if posts else None,
            "page_title": "Notes — Lin's World",
            "meta_description": (
                "Field notes on building AI systems: a local face scorer measured against its "
                "target, an OpenCLIP image tower rebuilt in NumPy, and an Iris classifier replayed."
            ),
        },
    )


def post_detail(request, pk):
    """Public article page: full text for everyone, edit action only for the owner."""
    post = get_object_or_404(BlogPost.objects.select_related("owner"), pk=pk)
    body_html, toc = render_article(post.text)
    hero_html = render_hero(post.hero_key) if post.hero_key else ""

    # Next note: the older post after this one, or wrap to the newest one.
    next_post = (
        BlogPost.objects.filter(date_added__lt=post.date_added).order_by("-date_added").first()
        or BlogPost.objects.exclude(pk=post.pk).order_by("-date_added").first()
    )
    can_edit = request.user.is_authenticated and post.owner_id == request.user.id

    return render(
        request,
        "blogs/post_detail.html",
        {
            "post": post,
            "body_html": body_html,
            "toc": toc,
            "hero_html": hero_html,
            "next_post": next_post,
            "can_edit": can_edit,
            "page_title": f"{post.title} — Lin's World",
            "meta_description": post.intro,
            "page_type": "article",
        },
    )


@login_required
def post_create(request):
    """Signed-in users can publish a post; the owner is always the signed-in user."""
    if request.method == "POST":
        form = PostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.owner = request.user
            post.save()
            messages.success(request, "Note published. You can edit it whenever you are signed in.")
            return redirect(post.get_absolute_url())
    else:
        form = PostForm()
    return render(
        request,
        "blogs/post_edit.html",
        {
            "form": form,
            "editing": False,
            "page_title": "Write a post — Lin's World",
            "meta_description": "Publish a new note to the blog.",
        },
    )


@login_required
def post_edit(request, pk):
    """Only the owner may edit. The owner check runs before the form is bound to data."""
    post = get_object_or_404(BlogPost.objects.select_related("owner"), pk=pk)
    if post.owner_id != request.user.id:
        return render(
            request,
            "blogs/403.html",
            {
                "post": post,
                "page_title": "Edit refused — Lin's World",
                "meta_description": "This note belongs to another account.",
            },
            status=403,
        )

    if request.method == "POST":
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, "Changes saved. The note keeps its original author and date.")
            return redirect(post.get_absolute_url())
    else:
        form = PostForm(instance=post)

    return render(
        request,
        "blogs/post_edit.html",
        {
            "form": form,
            "editing": True,
            "post": post,
            "page_title": f"Edit: {post.title} — Lin's World",
            "meta_description": "Edit your note.",
        },
    )


def signup(request):
    """Create a reader account and sign it in immediately."""
    if request.user.is_authenticated:
        return redirect("post_list")
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.username}. Your account is ready to publish.")
            return redirect("post_list")
    else:
        form = SignupForm()
    return render(
        request,
        "registration/signup.html",
        {
            "form": form,
            "page_title": "Create an account — Lin's World",
            "meta_description": "Create an account to publish and edit notes on Lin's World.",
        },
    )


@require_GET
def legacy_css(request):
    """Serve the stylesheet used by the preserved project pages."""
    css_path = Path(settings.BASE_DIR) / "project.css"
    return FileResponse(open(css_path, "rb"), content_type="text/css")


def permission_denied(request, exception=None):
    """Fallback 403 handler for any other permission failure."""
    return render(
        request,
        "blogs/403.html",
        {"page_title": "Access refused — Lin's World", "meta_description": "Access refused."},
        status=403,
    )


def page_not_found(request, exception=None):
    return render(
        request,
        "blogs/404.html",
        {"page_title": "Page not found — Lin's World", "meta_description": "Page not found."},
        status=404,
    )
