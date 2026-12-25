from django.db import models
from django.db.models.functions import Lower
from django.urls import reverse
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("name"), name="category_name_ci_unique"),
        ]
        ordering = ["name"]
        verbose_name_plural = "Categorías"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    def get_rename_url(self):
        return reverse("management:category_rename", kwargs={"slug": self.slug})

    def get_delete_url(self):
        return reverse("management:category_delete", kwargs={"slug": self.slug})
