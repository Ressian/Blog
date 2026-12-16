from django.db import migrations

OLD = (
    "The first note in the journal, [the face scorer that missed its target](/journal/), "
    "closes the loop with the outside view."
)
NEW = (
    "The first note, [the face scorer that missed its target](/journal/), "
    "closes the loop with the outside view."
)


def rename_in_posts(apps, old, new):
    BlogPost = apps.get_model("blogs", "BlogPost")
    for post in BlogPost.objects.all():
        if old in post.text:
            post.text = post.text.replace(old, new)
            post.save(update_fields=["text"])


def forwards(apps, schema_editor):
    rename_in_posts(apps, OLD, NEW)


def backwards(apps, schema_editor):
    rename_in_posts(apps, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [
        ("blogs", "0002_seed_blog"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
