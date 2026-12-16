from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import BlogPost


class PostForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = ["title", "text"]
        labels = {"title": "Title", "text": "Article text"}
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "jinput",
                    "maxlength": 200,
                    "autocomplete": "off",
                    "placeholder": "Name the thing you measured",
                }
            ),
            "text": forms.Textarea(
                attrs={
                    "class": "jtextarea",
                    "rows": 18,
                    "placeholder": "Start with the result the reader needs. Leave a blank line between paragraphs.",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].error_messages["required"] = "Use at least 3 characters for the title."
        self.fields["text"].error_messages["required"] = "Write the article text before publishing."

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 3:
            raise forms.ValidationError("Use at least 3 characters for the title.")
        return title

    def clean_text(self):
        text = self.cleaned_data["text"].strip()
        if not text:
            raise forms.ValidationError("Write the article text before publishing.")
        if len(text) > 100_000:
            raise forms.ValidationError("Keep the article under 100,000 characters.")
        return text


class JournalLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Username",
        widget=forms.TextInput(
            attrs={"class": "jinput", "autocomplete": "username", "autocapitalize": "none"}
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "jinput", "autocomplete": "current-password"}
        ),
    )


class SignupForm(UserCreationForm):
    username = forms.CharField(
        label="Username",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "jinput", "autocomplete": "username"}),
        help_text="Letters, digits and @/./+/-/_ only. This name appears as the post owner.",
    )
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"class": "jinput", "autocomplete": "new-password"}),
        help_text="At least 8 characters, not entirely numeric.",
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(attrs={"class": "jinput", "autocomplete": "new-password"}),
        help_text="Enter the same password once more.",
    )
