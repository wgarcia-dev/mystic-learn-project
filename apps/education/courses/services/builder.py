from contextlib import contextmanager

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models.fields.files import FileField

from apps.education.courses.models import (
    Course,
    File,
    Image,
    Lesson,
    LessonBlock,
    Module,
    Quiz,
    Text,
    Title,
    Video,
)


def _require_structure_permission(actor, course):
    from apps.education.courses.policies import can_manage_course_structure

    if not can_manage_course_structure(actor, course):
        raise PermissionDenied("No puedes modificar la estructura de este curso.")


@transaction.atomic
def create_lesson(*, actor, module, cleaned_data):
    _require_structure_permission(actor, module.course)
    return Lesson.objects.create(module=module, **cleaned_data)


@transaction.atomic
def update_lesson(*, actor, lesson, cleaned_data):
    _require_structure_permission(actor, lesson.course)
    lesson = Lesson.objects.select_for_update().get(pk=lesson.pk)
    lesson.title = cleaned_data["title"]
    lesson.description = cleaned_data["description"]
    lesson.is_published = cleaned_data["is_published"]
    lesson.experience_points = cleaned_data.get(
        "experience_points", lesson.experience_points
    )
    lesson.save(
        update_fields=["title", "description", "is_published", "experience_points"]
    )
    return lesson


@transaction.atomic
def set_lesson_publication(*, actor, lesson, is_published):
    _require_structure_permission(actor, lesson.course)
    lesson = Lesson.objects.select_for_update().get(pk=lesson.pk)
    if is_published and not lesson.blocks.exists():
        raise ValueError("Añade al menos un bloque antes de publicar la lección.")
    lesson.is_published = is_published
    lesson.save(update_fields=["is_published"])
    return lesson


@transaction.atomic
def create_block(*, actor, lesson, block_type, form):
    _require_structure_permission(actor, lesson.module.course)
    if not form.is_valid():
        raise ValueError(form.errors.get_json_data())
    item = form.save(commit=False)
    item.owner = actor
    with track_stored_file_changes(item):
        item.save()
        Lesson.objects.filter(pk=lesson.pk).update(is_published=True)
        return LessonBlock.objects.create(
            lesson=lesson,
            content_type=ContentType.objects.get_for_model(item),
            object_id=item.pk,
        )


def _stored_files(item):
    files = []
    for field in item._meta.fields:
        if isinstance(field, FileField):
            value = getattr(item, field.name)
            if value and value.name:
                files.append((value.storage, value.name))
    if isinstance(item, Quiz):
        for question in item.questions.all():
            files.extend(_stored_files(question))
    return files


def _direct_stored_files(item):
    files = []
    for field in item._meta.fields:
        if isinstance(field, FileField):
            value = getattr(item, field.name)
            if value and value.name:
                files.append((value.storage, value.name))
    return files


def _file_keys(files):
    return {(id(storage), name) for storage, name in files}


def _delete_files(files):
    for storage, name in files:
        storage.delete(name)


def _delete_files_after_commit(files):
    for storage, name in files:
        transaction.on_commit(lambda storage=storage, name=name: storage.delete(name))


@contextmanager
def track_stored_file_changes(item):
    """Reconcile direct FileFields while keeping failed writes recoverable."""
    previous = []
    if item.pk:
        persisted = item.__class__._default_manager.filter(pk=item.pk).first()
        if persisted is not None:
            previous = _direct_stored_files(persisted)
    previous_keys = _file_keys(previous)
    try:
        yield
    except Exception:
        _delete_files(
            file_ref
            for file_ref in _direct_stored_files(item)
            if (id(file_ref[0]), file_ref[1]) not in previous_keys
        )
        raise
    else:
        current_keys = _file_keys(_direct_stored_files(item))
        _delete_files_after_commit(
            file_ref
            for file_ref in previous
            if (id(file_ref[0]), file_ref[1]) not in current_keys
        )


@transaction.atomic
def delete_owned_course_content(*, actor, owner):
    """Delete an owner's course graph and every owned generic content object."""
    for course in list(Course.objects.select_for_update().filter(owner=owner)):
        delete_course(actor=actor, course=course)

    for model in (Title, Text, Video, Image, File, Quiz):
        content_type = ContentType.objects.get_for_model(model)
        for item in list(model.objects.select_for_update().filter(owner=owner)):
            blocks = list(
                LessonBlock.objects.filter(
                    content_type=content_type,
                    object_id=item.pk,
                ).select_related("lesson__module__course", "content_type")
            )
            for block in blocks:
                delete_block(actor=actor, block=block)
            if model.objects.filter(pk=item.pk).exists():
                files = _stored_files(item)
                item.delete()
                _delete_files_after_commit(files)


@transaction.atomic
def delete_block(*, actor, block):
    _require_structure_permission(actor, block.course)
    block = LessonBlock.objects.select_for_update().get(pk=block.pk)
    item = block.item
    files = _stored_files(item) if item else []
    shared = (
        LessonBlock.objects.filter(
            content_type_id=block.content_type_id,
            object_id=block.object_id,
        )
        .exclude(pk=block.pk)
        .exists()
    )
    lesson = block.lesson
    block.delete()
    if lesson.is_published and not LessonBlock.objects.filter(lesson=lesson).exists():
        lesson.is_published = False
        lesson.save(update_fields=["is_published"])
    if item is not None and not shared:
        item.delete()
        _delete_files_after_commit(files)


@transaction.atomic
def delete_lesson(*, actor, lesson):
    _require_structure_permission(actor, lesson.course)
    lesson = Lesson.objects.select_for_update().get(pk=lesson.pk)
    for block in list(lesson.blocks.select_related("content_type")):
        delete_block(actor=actor, block=block)
    lesson.delete()


@transaction.atomic
def delete_module(*, actor, module):
    _require_structure_permission(actor, module.course)
    module = (
        Module.objects.select_for_update().select_related("course").get(pk=module.pk)
    )
    for lesson in list(module.lessons.all()):
        delete_lesson(actor=actor, lesson=lesson)
    module.delete()


@transaction.atomic
def delete_course(*, actor, course):
    _require_structure_permission(actor, course)
    course = Course.objects.select_for_update().get(pk=course.pk)
    if course.enrollments.exists() or course.payments.exists():
        raise ValidationError(
            "No se puede eliminar un curso con alumnos inscritos o movimientos de pago. "
            "Se deben conservar su historial y sus comprobantes."
        )
    cover_files = _stored_files(course)
    for module in list(course.modules.all()):
        delete_module(actor=actor, module=module)
    course.delete()
    _delete_files_after_commit(cover_files)


def _validated_order(objects, ordered_ids):
    try:
        normalized = [int(value) for value in ordered_ids]
    except (TypeError, ValueError) as exc:
        raise ValueError("El orden contiene identificadores inválidos.") from exc
    current_ids = {obj.pk for obj in objects}
    if len(normalized) != len(set(normalized)) or set(normalized) != current_ids:
        raise ValueError("El orden debe incluir cada elemento exactamente una vez.")
    by_id = {obj.pk: obj for obj in objects}
    return [by_id[pk] for pk in normalized]


def _persist_unique_order(model, ordered):
    temporary_start = (
        max((obj.order or 0 for obj in ordered), default=0) + len(ordered) + 1
    )
    for index, obj in enumerate(ordered):
        obj.order = temporary_start + index
    model.objects.bulk_update(ordered, ["order"])
    for index, obj in enumerate(ordered):
        obj.order = index
    model.objects.bulk_update(ordered, ["order"])


@transaction.atomic
def reorder_modules(*, actor, course, ordered_ids, offset=0, page_size=5):
    _require_structure_permission(actor, course)
    modules = list(course.modules.select_for_update().order_by("order", "pk"))
    if offset < 0 or offset >= max(len(modules), 1):
        raise ValueError("El desplazamiento del orden es inválido.")
    expected = modules[offset : offset + page_size]
    ordered = _validated_order(expected, ordered_ids)
    temporary_start = (
        max((module.order or 0 for module in modules), default=0) + len(modules) + 1
    )
    for index, module in enumerate(ordered):
        module.order = temporary_start + index
    Module.objects.bulk_update(ordered, ["order"])
    for index, module in enumerate(ordered, start=offset):
        module.order = index
    Module.objects.bulk_update(ordered, ["order"])


@transaction.atomic
def reorder_lessons(*, actor, module, ordered_ids):
    _require_structure_permission(actor, module.course)
    lessons = list(module.lessons.select_for_update())
    ordered = _validated_order(lessons, ordered_ids)
    _persist_unique_order(Lesson, ordered)


@transaction.atomic
def reorder_blocks(*, actor, lesson, ordered_ids):
    _require_structure_permission(actor, lesson.module.course)
    blocks = list(lesson.blocks.select_for_update())
    ordered = _validated_order(blocks, ordered_ids)
    _persist_unique_order(LessonBlock, ordered)
