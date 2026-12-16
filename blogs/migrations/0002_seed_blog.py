from django.contrib.auth.hashers import make_password
from django.db import migrations
from django.utils import timezone

from blogs.seed_data import ARTICLES, DEMO_USERS


def seed_blog(apps, schema_editor):
    User = apps.get_model("auth", "User")
    BlogPost = apps.get_model("blogs", "BlogPost")

    users = {}
    for spec in DEMO_USERS:
        user = User.objects.filter(username=spec["username"]).first()
        if user is None:
            user = User.objects.create(
                username=spec["username"],
                email=spec["email"],
                password=make_password(spec["password"]),
                first_name=spec.get("first_name", ""),
                is_staff=spec["is_staff"],
                is_superuser=spec["is_superuser"],
                is_active=True,
                date_joined=timezone.now(),
            )
        users[spec["username"]] = user

    for article in ARTICLES:
        if BlogPost.objects.filter(title=article["title"]).exists():
            continue
        BlogPost.objects.create(
            title=article["title"],
            text=article["text"],
            date_added=article["date_added"],
            owner=users[article["owner"]],
        )


def unseed_blog(apps, schema_editor):
    BlogPost = apps.get_model("blogs", "BlogPost")
    User = apps.get_model("auth", "User")
    BlogPost.objects.filter(title__in=[a["title"] for a in ARTICLES]).delete()
    User.objects.filter(username__in=[u["username"] for u in DEMO_USERS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("blogs", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_blog, unseed_blog),
    ]
