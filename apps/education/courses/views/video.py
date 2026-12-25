import mimetypes
import re

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.views import View

from apps.education.courses.models import LessonBlock, Question, Quiz, Video

from .downloads import _authorize_block_access


def video_response(request, field):
    if not field or not field.storage.exists(field.name):
        raise Http404("Video no encontrado.")
    size = field.size
    start, end, status = 0, size - 1, 200
    value = request.headers.get("Range", "")
    if value:
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", value)
        try:
            if not match or not any(match.groups()):
                raise ValueError
            first, last = match.groups()
            if not first:
                length = int(last)
                if length <= 0:
                    raise ValueError
                start = max(0, size - length)
            else:
                start = int(first)
                end = min(int(last), size - 1) if last else size - 1
            if start >= size or start > end:
                raise ValueError
            status = 206
        except ValueError:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            return response

    def chunks(stream):
        remaining = end - start + 1
        try:
            stream.seek(start)
            while remaining > 0:
                data = stream.read(min(64 * 1024, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data
        finally:
            stream.close()

    if request.method == "HEAD":
        response = HttpResponse(status=status)
    else:
        stream = field.open("rb")
        response = StreamingHttpResponse(chunks(stream), status=status)
        response._resource_closers.append(stream.close)
    response["Content-Type"] = mimetypes.guess_type(field.name)[0] or "video/mp4"
    response["Content-Length"] = max(0, end - start + 1)
    response["Accept-Ranges"] = "bytes"
    response["Content-Disposition"] = "inline"
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    if status == 206:
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    return response


class VideoStreamView(LoginRequiredMixin, View):
    def get(self, request, block_id, question_id=None):
        block = get_object_or_404(
            LessonBlock.objects.select_related(
                "lesson__module__course", "content_type"
            ),
            pk=block_id,
        )
        _authorize_block_access(request, block)
        if question_id is not None:
            if not isinstance(block.item, Quiz):
                raise Http404
            field = get_object_or_404(
                Question, pk=question_id, quiz_id=block.object_id
            ).video
        else:
            if not isinstance(block.item, Video):
                raise Http404
            field = block.item.video_file
        return video_response(request, field)

    head = get
