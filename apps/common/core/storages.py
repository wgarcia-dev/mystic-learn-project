import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateMediaStorage(FileSystemStorage):
    """Local storage for files that must only be served by authorized views."""

    @property
    def base_location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        raise ValueError("Private media does not have a public URL.")


class PrivateVideoStorage(PrivateMediaStorage):
    """New videos are private; legacy media is read without moving/deleting files."""

    def _legacy(self):
        return FileSystemStorage(location=settings.MEDIA_ROOT)

    def _open(self, name, mode="rb"):
        if not super().exists(name) and mode == "rb":
            return self._legacy().open(name, mode)
        return super()._open(name, mode)

    def exists(self, name):
        return super().exists(name) or self._legacy().exists(name)

    def size(self, name):
        return super().size(name) if super().exists(name) else self._legacy().size(name)
