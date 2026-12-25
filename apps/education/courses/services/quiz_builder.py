import json

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.education.courses.services.builder import (
    _delete_files,
    _delete_files_after_commit,
    _file_keys,
    _stored_files,
)
from apps.education.courses.validators import (
    FILE_EXTENSIONS,
    IMAGE_EXTENSIONS,
    IMAGE_SIGNATURES,
    MAX_FILE_SIZE,
    MAX_QUESTION_IMAGE_SIZE,
    MP4_SIGNATURES,
    VIDEO_EXTENSIONS,
    WEBM_SIGNATURES,
    validate_file_signature,
    validate_forbidden_extensions,
    validate_generic_file_content,
    validate_notebook_json,
    validate_upload_file,
)


@transaction.atomic
def build_quiz_questions(quiz, raw, files=None, existing_media=None):
    """Replace a quiz's questions and reconcile their stored media safely."""
    old_files = [
        file_ref
        for question in quiz.questions.all()
        for file_ref in _stored_files(question)
    ]
    if not raw:
        raise ValidationError("El quiz debe incluir al menos una pregunta.")

    try:
        data = json.loads(raw)
    except (ValueError, TypeError) as error:
        raise ValidationError("Las preguntas deben contener JSON válido.") from error
    if not isinstance(data, list) or any(not isinstance(entry, dict) for entry in data):
        raise ValidationError("Las preguntas deben ser una lista JSON válida.")
    if not data:
        raise ValidationError("El quiz debe incluir al menos una pregunta.")

    media_specs = {
        "image": (
            "imagen de pregunta",
            IMAGE_EXTENSIONS,
            MAX_QUESTION_IMAGE_SIZE,
            IMAGE_SIGNATURES,
        ),
        "video": (
            "video de pregunta",
            VIDEO_EXTENSIONS,
            2 * 1024 * 1024 * 1024,
            (*MP4_SIGNATURES, *WEBM_SIGNATURES),
        ),
        "attachment": ("archivo de pregunta", FILE_EXTENSIONS, MAX_FILE_SIZE, None),
    }

    normalized_questions = []
    for index, entry in enumerate(data):
        text = (entry.get("text") or "").strip()
        raw_choices = entry.get("choices")
        if not isinstance(raw_choices, list):
            raise ValidationError(f"La pregunta {index + 1} debe incluir opciones.")
        if (
            not isinstance(raw_choices, list)
            or len(raw_choices) < 2
            or any(
                not isinstance(choice, str) or not choice.strip()
                for choice in raw_choices
            )
        ):
            raise ValidationError(
                f"La pregunta {index + 1} necesita texto y al menos dos opciones."
            )
        choices = [choice.strip() for choice in raw_choices]
        if not text:
            raise ValidationError(f"La pregunta {index + 1} necesita texto.")

        question_id = entry.get("id")
        if question_id is not None and (
            isinstance(question_id, bool) or not str(question_id).isdigit()
        ):
            raise ValidationError(
                f"La pregunta {index + 1} tiene un identificador inválido."
            )
        question_id = int(question_id) if question_id is not None else None

        correct = entry.get("correct")
        raw_correct = correct if isinstance(correct, list) else [correct]
        if not raw_correct or any(
            isinstance(value, bool) or not str(value).isdigit() for value in raw_correct
        ):
            raise ValidationError(
                f"La pregunta {index + 1} necesita una respuesta correcta vÃ¡lida."
            )
        correct_set = {int(value) for value in raw_correct}
        if not correct_set or any(
            value < 0 or value >= len(choices) for value in correct_set
        ):
            raise ValidationError(
                f"La pregunta {index + 1} contiene una respuesta correcta fuera de rango."
            )
        normalized_questions.append((question_id, text, choices, correct_set))

        for field_name, (
            label,
            extensions,
            max_size,
            signatures,
        ) in media_specs.items():
            upload = files.get(f"q_{field_name}_{index}") if files else None
            if not upload:
                continue
            validate_forbidden_extensions(upload, label)
            validate_upload_file(upload, extensions, max_size, label)
            if signatures:
                validate_file_signature(upload, signatures, label)
            elif field_name == "attachment":
                validate_generic_file_content(upload, label)
                validate_notebook_json(upload, label)

    quiz.questions.all().delete()
    existing_media = existing_media or {}
    submitted_ids = [
        question[0] for question in normalized_questions if question[0] is not None
    ]
    if len(submitted_ids) != len(set(submitted_ids)) or any(
        question_id not in existing_media for question_id in submitted_ids
    ):
        raise ValidationError("Las preguntas enviadas no pertenecen a este quiz.")
    created_questions = []
    try:
        for index, (question_id, text, choices, correct_set) in enumerate(
            normalized_questions
        ):
            question = quiz.questions.create(text=text, order=index)
            created_questions.append(question)
            previous = existing_media.get(question_id, {})
            update_fields = []
            for field_name in media_specs:
                upload = files.get(f"q_{field_name}_{index}") if files else None
                media_file = upload or previous.get(field_name)
                if media_file:
                    setattr(question, field_name, media_file)
                    update_fields.append(field_name)
            if update_fields:
                question.save(update_fields=update_fields)

            for choice_index, choice_text in enumerate(choices):
                question.choices.create(
                    text=choice_text,
                    is_correct=choice_index in correct_set,
                )
    except Exception:
        new_files = [
            file_ref
            for question in created_questions
            for file_ref in _stored_files(question)
        ]
        old_keys = _file_keys(old_files)
        _delete_files(
            file_ref
            for file_ref in new_files
            if (id(file_ref[0]), file_ref[1]) not in old_keys
        )
        raise

    new_keys = {
        key
        for question in created_questions
        for key in _file_keys(_stored_files(question))
    }
    _delete_files_after_commit(
        file_ref
        for file_ref in old_files
        if (id(file_ref[0]), file_ref[1]) not in new_keys
    )
