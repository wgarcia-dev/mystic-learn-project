from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from apps.education.courses.models.category import Category


def _clean_name(name) -> str:
    return " ".join((name or "").split())


def _raise_duplicate(name: str, *, exclude_pk=None) -> None:
    queryset = Category.objects.all()

    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)

    if any(
        _clean_name(existing).casefold() == name.casefold()
        for existing in queryset.values_list("name", flat=True)
    ):
        raise ValidationError("Ya existe una categoría con ese nombre.")


def _unique_slug(name: str, *, exclude_pk=None) -> str:
    base = slugify(name) or "categoria"
    slug = base
    counter = 1
    queryset = Category.objects.filter(slug=slug)

    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)

    while queryset.exists():
        slug = f"{base}-{counter}"
        counter += 1
        queryset = Category.objects.filter(slug=slug)

        if exclude_pk is not None:
            queryset = queryset.exclude(pk=exclude_pk)

    return slug


def create_category(name) -> Category:
    cleaned = _clean_name(name)

    if not cleaned:
        raise ValidationError("El nombre de la categoría no puede estar vacío.")

    _raise_duplicate(cleaned)

    try:
        with transaction.atomic():
            return Category.objects.create(name=cleaned, slug=_unique_slug(cleaned))
    except IntegrityError as error:
        raise ValidationError("Ya existe una categoría con ese nombre.") from error


def rename_category(category, name) -> Category:
    cleaned = _clean_name(name)

    if not cleaned:
        raise ValidationError("El nombre de la categoría no puede estar vacío.")

    _raise_duplicate(cleaned, exclude_pk=category.pk)

    try:
        with transaction.atomic():
            category.name = cleaned
            category.slug = _unique_slug(cleaned, exclude_pk=category.pk)
            category.save(update_fields=["name", "slug"])
            return category
    except IntegrityError as error:
        category.refresh_from_db(fields=["name", "slug"])
        raise ValidationError("Ya existe una categoría con ese nombre.") from error


def delete_category(category) -> None:
    category.delete()
