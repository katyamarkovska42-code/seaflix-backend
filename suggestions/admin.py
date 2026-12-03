from django.contrib import admin

from suggestions.models import FilmSuggestion, Vote


@admin.register(FilmSuggestion)
class FilmSuggestionAdmin(admin.ModelAdmin):
    list_display = (
        'film',
        'suggested_by',
        'status',
        'created_at',
    )
    list_filter = ('status',)
    search_fields = (
        'film__title',
        'suggested_by__username',
    )
    ordering = ('-created_at',)


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = (
        'suggestion',
        'user',
        'created_at',
    )
    search_fields = (
        'suggestion__film__title',
        'user__username',
    )
