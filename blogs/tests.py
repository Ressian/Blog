from datetime import timedelta

from django.contrib.auth import get_user_model
from django.template.defaultfilters import date as format_date
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BlogPost

User = get_user_model()


class JournalPublicTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("alice", password="StrongPass!234")
        cls.post = BlogPost.objects.create(
            title="A note from the owner",
            text=(
                "Topic: Test note · 01\n\n"
                "First paragraph explains the result in plain words.\n\n"
                "## A section heading\n\n"
                "Body text under the heading with **bold** and `code`."
            ),
            owner=cls.owner,
        )

    def test_journal_list_is_public_and_shows_title_and_date(self):
        older = BlogPost.objects.create(
            title="An older note from the owner",
            text="An earlier paragraph that should sit lower in the archive.",
            owner=self.owner,
            date_added=timezone.now() - timedelta(days=3),
        )
        response = self.client.get(reverse("post_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A note from the owner")
        self.assertContains(response, "An older note from the owner")
        # The date is checked against the stored value, not a hardcoded year.
        added = timezone.localtime(self.post.date_added)
        self.assertContains(
            response,
            f'<time datetime="{added:%Y-%m-%d}">{format_date(added, "M j, Y")}</time>',
        )
        body = response.content.decode()
        self.assertLess(body.index(self.post.title), body.index(older.title))
        self.assertContains(response, "Read all notes")
        self.assertContains(response, "Sign in")
        self.assertNotContains(response, "Write a post")

    def test_post_detail_is_public_and_renders_full_text(self):
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "First paragraph explains the result in plain words.")
        self.assertContains(response, '<h2 id="section-1">A section heading</h2>', html=False)
        self.assertContains(response, "<strong>bold</strong>")
        self.assertContains(response, "<code>code</code>")
        self.assertNotContains(response, "Edit this post")

    def test_seeded_posts_and_accounts_exist_after_migrations(self):
        mina = User.objects.get(username="mina")
        self.assertTrue(mina.is_superuser and mina.is_staff)
        self.assertEqual(mina.first_name, "Lin")
        self.assertTrue(mina.check_password("MinaBlog!2026"))
        self.assertTrue(User.objects.filter(username="kai").exists())
        self.assertTrue(User.objects.get(username="kai").check_password("KaiBlog!2026"))
        self.assertGreaterEqual(BlogPost.objects.count(), 2)
        seeded = BlogPost.objects.filter(
            title__in=["What the face scorer learned from missing its target",
                       "Rebuild the encoder, draw the boundary: two ways to see a model"]
        )
        self.assertEqual(seeded.count(), 2)
        self.assertTrue(all(post.owner_id == mina.pk for post in seeded))

    def test_seeded_articles_render_with_exhibits(self):
        face = BlogPost.objects.get(title__startswith="What the face scorer")
        rebuild = BlogPost.objects.get(title__startswith="Rebuild the encoder")
        response = self.client.get(face.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "68.09%")
        self.assertContains(response, "Exhibit 01")
        response = self.client.get(rebuild.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Exhibit 05")
        self.assertContains(response, "[B,49,3072]")

    def test_user_html_is_escaped(self):
        post = BlogPost.objects.create(
            title="Script test",
            text="A paragraph with <script>alert('x')</script> inside it.",
            owner=self.owner,
        )
        response = self.client.get(post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "<script>alert('x')</script>", html=False)
        self.assertContains(response, "&lt;script&gt;alert")


class JournalPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("alice", password="StrongPass!234")
        cls.other = User.objects.create_user("bob", password="StrongPass!234")
        cls.post = BlogPost.objects.create(
            title="Owned by alice",
            text="Original text that must survive refused edits.",
            owner=cls.owner,
        )

    def test_anonymous_cannot_open_create_or_save(self):
        response = self.client.get(reverse("post_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        before = BlogPost.objects.count()
        response = self.client.post(
            reverse("post_create"), {"title": "Anon post", "text": "Should never be saved."}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(BlogPost.objects.count(), before)
        self.assertFalse(BlogPost.objects.filter(title="Anon post").exists())

    def test_anonymous_cannot_edit(self):
        url = reverse("post_edit", args=[self.post.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        response = self.client.post(url, {"title": "Hacked", "text": "Changed by guest."})
        self.assertEqual(response.status_code, 302)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "Owned by alice")
        self.assertEqual(self.post.text, "Original text that must survive refused edits.")

    def test_owner_can_create_post_and_owner_is_signed_in_user(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("post_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Write a new note")

        response = self.client.post(
            reverse("post_create"),
            {"title": "Fresh note from alice", "text": "A new note with enough words to read."},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        post = BlogPost.objects.get(title="Fresh note from alice")
        self.assertEqual(post.owner, self.owner)
        self.assertIsNotNone(post.date_added)

    def test_create_form_rejects_empty_fields(self):
        self.client.force_login(self.owner)
        before = BlogPost.objects.count()
        response = self.client.post(reverse("post_create"), {"title": "  ", "text": "  "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BlogPost.objects.count(), before)
        self.assertContains(response, "Use at least 3 characters for the title.")
        self.assertContains(response, "Write the article text before publishing.")

    def test_owner_can_edit_and_change_persists_as_same_record(self):
        self.client.force_login(self.owner)
        url = reverse("post_edit", args=[self.post.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Original text that must survive refused edits.")

        before_count = BlogPost.objects.count()
        response = self.client.post(
            url,
            {"title": "Renamed by alice", "text": "Edited body saved by the owner."},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Renamed by alice")
        self.assertContains(response, "Changes saved.")
        self.assertEqual(BlogPost.objects.count(), before_count)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "Renamed by alice")
        self.assertEqual(self.post.text, "Edited body saved by the owner.")
        self.assertEqual(self.post.owner, self.owner)

    def test_other_account_edit_is_refused_before_form_processing(self):
        self.client.force_login(self.other)
        url = reverse("post_edit", args=[self.post.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "This note belongs to another account.", status_code=403)

        response = self.client.post(url, {"title": "Changed by bob", "text": "Should be refused."})
        self.assertEqual(response.status_code, 403)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "Owned by alice")
        self.assertEqual(self.post.text, "Original text that must survive refused edits.")
        self.assertEqual(self.post.owner, self.owner)

    def test_other_account_can_still_read_post(self):
        self.client.force_login(self.other)
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Original text that must survive refused edits.")
        self.assertNotContains(response, "Edit this post")

    def test_owner_sees_edit_link(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit this post")

    def test_post_without_csrf_token_is_rejected_without_writing(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        before = BlogPost.objects.count()
        response = client.post(
            reverse("post_create"),
            {"title": "No token post", "text": "This must never reach the database."},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(BlogPost.objects.count(), before)
        self.assertFalse(BlogPost.objects.filter(title="No token post").exists())


class AccountFlowTests(TestCase):
    def test_signup_creates_user_and_signs_them_in(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "newreader",
                "password1": "LongUniquePass!987",
                "password2": "LongUniquePass!987",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(username="newreader").exists())
        self.assertContains(response, "Write a post")

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("signup"),
            {"username": "mismatch", "password1": "LongUniquePass!987", "password2": "OtherPass!987"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="mismatch").exists())

    def test_login_and_logout_flow(self):
        User.objects.create_user("carol", password="LongUniquePass!987")
        response = self.client.post(
            reverse("login"), {"username": "carol", "password": "LongUniquePass!987"}, follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Write a post")

        response = self.client.post(reverse("logout"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Write a post")

    def test_login_next_returns_to_create_page(self):
        User.objects.create_user("dave", password="LongUniquePass!987")
        response = self.client.post(
            "/accounts/login/?next=/journal/new/",
            {"username": "dave", "password": "LongUniquePass!987"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/journal/new/")

    def test_wrong_password_shows_error(self):
        User.objects.create_user("erin", password="LongUniquePass!987")
        response = self.client.post(
            reverse("login"), {"username": "erin", "password": "WrongPassword!1"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please enter a correct username and password.")


class AssignmentScenarioTests(TestCase):
    """The four rows of the assignment's permission table, using the seeded accounts."""

    @classmethod
    def setUpTestData(cls):
        cls.mina = User.objects.get(username="mina")
        cls.kai = User.objects.get(username="kai")
        cls.post = BlogPost.objects.filter(owner=cls.mina).first()

    def test_guest_can_read_homepage_and_article(self):
        self.assertEqual(self.client.get(reverse("post_list")).status_code, 200)
        self.assertEqual(self.client.get(self.post.get_absolute_url()).status_code, 200)

    def test_guest_is_sent_to_login_for_new_and_edit(self):
        for url in (reverse("post_create"), reverse("post_edit", args=[self.post.pk])):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith("/accounts/login/"))

    def test_mina_publishes_a_post_then_edits_its_title(self):
        self.client.force_login(self.mina)
        response = self.client.post(
            reverse("post_create"),
            {"title": "Mina's draft title", "text": "First paragraph of the draft note."},
        )
        self.assertEqual(response.status_code, 302)
        note = BlogPost.objects.get(title="Mina's draft title")
        self.assertEqual(note.owner, self.mina)

        edit_url = reverse("post_edit", args=[note.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 200)
        response = self.client.post(
            edit_url,
            {"title": "Mina's revised title", "text": "First paragraph of the draft note."},
        )
        self.assertEqual(response.status_code, 302)
        note.refresh_from_db()
        self.assertEqual(note.title, "Mina's revised title")
        self.assertEqual(BlogPost.objects.filter(pk=note.pk).count(), 1)
        self.assertContains(self.client.get(note.get_absolute_url()), "Mina&#x27;s revised title")

    def test_kai_cannot_edit_mina_post(self):
        self.client.force_login(self.kai)
        url = reverse("post_edit", args=[self.post.pk])
        before = self.post.title
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Edit refused", status_code=403)
        response = self.client.post(url, {"title": "Taken over by Kai", "text": "Changed."})
        self.assertEqual(response.status_code, 403)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, before)
        self.assertContains(self.client.get(self.post.get_absolute_url()), before)


class PostModelTests(TestCase):
    def test_helpers_derive_topic_deck_and_reading_time(self):
        owner = User.objects.create_user("frank", password="LongUniquePass!987")
        post = BlogPost.objects.create(
            owner=owner,
            title="Helpers",
            text="Topic: Project note · 09\n\nFirst paragraph is the deck.\n\n## Heading\n\n" + "word " * 440,
        )
        self.assertEqual(post.topic, "Project note · 09")
        self.assertEqual(post.deck, "First paragraph is the deck.")
        self.assertGreaterEqual(post.read_minutes, 2)

    def test_default_topic_when_missing(self):
        owner = User.objects.create_user("grace", password="LongUniquePass!987")
        post = BlogPost.objects.create(owner=owner, title="Plain", text="Just a sentence.")
        self.assertEqual(post.topic, "Field note")
        self.assertEqual(post.read_minutes, 1)


class AdminTests(TestCase):
    """The superuser records posts in Django admin; staff-only access stays enforced."""

    def test_admin_requires_a_staff_account(self):
        changelist = reverse("admin:blogs_blogpost_changelist")
        self.assertEqual(self.client.get(changelist).status_code, 302)
        self.client.force_login(User.objects.get(username="kai"))
        self.assertEqual(self.client.get(changelist).status_code, 302)

    def test_superuser_adds_post_and_blank_owner_becomes_signed_in_user(self):
        mina = User.objects.get(username="mina")
        self.client.force_login(mina)
        response = self.client.post(
            reverse("admin:blogs_blogpost_add"),
            {"title": "Added from admin", "text": "Entered by the superuser in Django admin."},
        )
        self.assertEqual(response.status_code, 302)
        post = BlogPost.objects.get(title="Added from admin")
        self.assertEqual(post.owner, mina)
        self.assertIsNotNone(post.date_added)
