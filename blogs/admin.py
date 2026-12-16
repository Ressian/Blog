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

    def save_model(self, request, obj, form, change):
        if not obj.owner_id:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
