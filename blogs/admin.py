from django.contrib import admin

from .models import BlogPost


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "date_added")
    list_filter = ("owner", "date_added")
    search_fields = ("title", "text")
    readonly_fields = ("date_added",)
    fields = ("title", "text", "owner", "date_added")
    ordering = ("-date_added",)

    def get_form(self, request, obj=None, change=False, **kwargs):
        """On the add form, let the superuser leave owner empty.

        The model field itself stays required; the signed-in user fills it in.
        """
        form_class = super().get_form(request, obj, change=change, **kwargs)
        if obj is None:
            owner_field = form_class.base_fields["owner"]
            owner_field.required = False
            owner_field.help_text = "Leave empty to make yourself the owner."
            signed_in_user = request.user

            def clean_owner(form_self):
                return form_self.cleaned_data.get("owner") or signed_in_user

            form_class.clean_owner = clean_owner
        return form_class

    def save_model(self, request, obj, form, change):
        if not obj.owner_id:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
