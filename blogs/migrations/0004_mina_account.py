"""Move the superuser from the old demo name ``lin`` to ``mina``.

Fresh databases already get ``mina`` from 0002; this migration upgrades databases
that were seeded before the account names were aligned with the assignment
(``mina`` = superuser / author, ``kai`` = second user).
"""

from django.contrib.auth.hashers import make_password
from django.db import migrations

OLD, NEW = "lin", "mina"
OLD_PASSWORD = "LinBlog!2026"
NEW_PASSWORD = "MinaBlog!2026"


def to_mina(apps, schema_editor):
    User = apps.get_model("auth", "User")
    old = User.objects.filter(username=OLD).first()
    new = User.objects.filter(username=NEW).first()
    if old is not None:
        if new is None:
            old.username = NEW
            old.email = "mina@example.com"
            old.first_name = "Lin"
            old.password = make_password(NEW_PASSWORD)
            old.is_staff = True
            old.is_superuser = True
            old.save()
            return
        # Both exist (unusual): keep posts reachable by moving them to mina.
        BlogPost = apps.get_model("blogs", "BlogPost")
        BlogPost.objects.filter(owner=old).update(owner=new)
        old.delete()
    if new is not None and new.first_name == "":
        new.first_name = "Lin"
        new.email = "mina@example.com"
        new.password = make_password(NEW_PASSWORD)
        new.is_staff = True
        new.is_superuser = True
        new.save()


def back_to_lin(apps, schema_editor):
    User = apps.get_model("auth", "User")
    mina = User.objects.filter(username=NEW).first()
    if mina is not None and not User.objects.filter(username=OLD).exists():
        mina.username = OLD
        mina.email = "lin@example.com"
        mina.first_name = ""
        mina.password = make_password(OLD_PASSWORD)
        mina.save()


class Migration(migrations.Migration):
    dependencies = [
        ("blogs", "0003_notes_wording"),
    ]

    operations = [
        migrations.RunPython(to_mina, back_to_lin),
    ]
