from django.contrib import admin

from apps.education.courses.models import (
    Category,
    Choice,
    Course,
    CourseCategory,
    File,
    Image,
    LessonBlock,
    Module,
    Question,
    Quiz,
    Text,
    Video,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "slug")


class CourseCategoryInline(admin.TabularInline):
    model = CourseCategory
    extra = 1


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "price", "level", "created_at")
    list_filter = ("level", "categories")
    search_fields = ("title", "slug", "overview")
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ("assistants",)
    inlines = [CourseCategoryInline]


@admin.register(CourseCategory)
class CourseCategoryAdmin(admin.ModelAdmin):
    list_display = ("course", "category")


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order")
    list_filter = ("course",)
    search_fields = ("title", "description", "course__title")


@admin.register(LessonBlock)
class LessonBlockAdmin(admin.ModelAdmin):
    list_display = ("lesson", "order", "content_type")
    list_filter = ("lesson__module__course",)
    search_fields = ("lesson__title",)


@admin.register(Text)
class TextAdmin(admin.ModelAdmin):
    list_display = ("title", "owner")
    search_fields = ("title", "content")


@admin.register(File)
class FileAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "file")


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "file")


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "url")


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "passing_score")
    search_fields = ("title", "description")


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("quiz", "text", "order", "image")
    fields = ("quiz", "text", "image", "order")
    inlines = [ChoiceInline]


@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):
    list_display = ("text", "question", "is_correct")
    list_filter = ("is_correct",)
