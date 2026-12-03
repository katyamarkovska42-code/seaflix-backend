from django.contrib import admin

from film_lists.models import UserFilmList


@admin.register(UserFilmList)
class UserFilmListAdmin(admin.ModelAdmin):
    list_display = ('user', 'film', 'status', 'rating', 'updated_at')
    list_filter = ('status', 'rating')
    search_fields = ('user__username', 'film__title')
    ordering = ('-updated_at',)
