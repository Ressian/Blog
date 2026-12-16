from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

import re


class BlogPost(models.Model):
    """One blog post. The four assignment fields are title, text, date_added and owner."""

    title = models.CharField(max_length=200)
    text = models.TextField(
        help_text="Full article. Blank lines separate paragraphs; '## ' starts a section."
    )
    date_added = models.DateTimeField(default=timezone.now, db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blog_posts",
    )

    class Meta:
        ordering = ["-date_added", "-pk"]

    def __str__(self):
        return f"{self.title} — {self.owner.username}"

    def get_absolute_url(self):
        return reverse("post_detail", args=[self.pk])

    @property
    def author_name(self):
        """Public byline: full name when set, otherwise the capitalised username."""
        owner = self.owner
        return owner.get_full_name() or owner.username.capitalize()

    # ---- presentation helpers derived from text (no extra database columns) ----

    def _plain_text(self):
        lines = []
        for line in self.text.replace("\r\n", "\n").split("\n"):
            raw = line.strip()
            if not raw or raw.startswith("Topic:") or raw.startswith("[["):
                continue
            raw = re.sub(r"^#{2,3}\s+", "", raw)
            raw = re.sub(r"^[>\-]\s+", "", raw)
            raw = raw.replace("**", "").replace("`", "")
            raw = re.sub(r"\[([^\]]+)\]\(((?:https?://|/(?!/))[^)\s]+)\)", r"\1", raw)
            lines.append(raw)
        return " ".join(lines)

    @property
    def topic(self):
        for line in self.text.replace("\r\n", "\n").split("\n"):
            if line.strip():
                if line.startswith("Topic:"):
                    return line.split(":", 1)[1].strip() or "Field note"
                break
        return "Field note"

    @property
    def intro(self):
        """The full first body paragraph, plain text. Used as the article standfirst."""
        lines = self.text.replace("\r\n", "\n").split("\n")
        collected = []
        started = False
        for line in lines:
            raw = line.strip()
            if not raw:
                if started:
                    break
                continue
            if raw.startswith(("Topic:", "[[")):
                continue
            if raw.startswith(("#", ">", "- ")):
                if started:
                    break
                continue
            collected.append(raw)
            started = True
        plain = " ".join(collected)
        plain = re.sub(r"\[([^\]]+)\]\(((?:https?://|/(?!/))[^)\s]+)\)", r"\1", plain)
        return plain.replace("**", "").replace("`", "").strip()

    @property
    def deck(self):
        """Shortened intro for cards and list rows."""
        plain = self.intro
        if len(plain) > 178:
            plain = plain[:175].rsplit(" ", 1)[0] + "…"
        return plain

    @property
    def read_minutes(self):
        plain = self._plain_text()
        words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", plain))
        cjk = len(re.findall(r"[\u4e00-\u9fff]", plain))
        return max(1, round((words + cjk / 1.8) / 220))

    @property
    def hero_key(self):
        match = re.search(r"\[\[hero:([a-z0-9_-]+)\]\]", self.text)
        return match.group(1) if match else None
