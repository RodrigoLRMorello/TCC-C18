"""Small in-memory object store at the AWS CLI client boundary; never contacts AWS."""

import hashlib
from pathlib import Path

from mutation_analysis.infrastructure.aws_s3 import S3Error


class MemoryS3:
    def __init__(self):
        self.objects = {}
        self.uploads = []
        self.fail_after = None

    def exists(self, uri):
        return uri in self.objects

    def upload(self, path, uri):
        if self.fail_after is not None and len(self.uploads) >= self.fail_after:
            raise S3Error("synthetic interrupted upload")
        self.objects[uri] = Path(path).read_bytes()
        self.uploads.append(uri)

    def publish_receipt(self, content, uri):
        self.objects.setdefault(uri, content)

    def read_small(self, uri):
        if uri not in self.objects:
            raise S3Error("synthetic missing object")
        return self.objects[uri]

    def digest(self, uri, size):
        content = self.read_small(uri)
        return hashlib.sha256(content).hexdigest(), len(content)

    def download(self, uri, destination, size):
        content = self.read_small(uri)
        with destination.open("xb") as stream:
            stream.write(content)
        return self.digest(uri, size)
