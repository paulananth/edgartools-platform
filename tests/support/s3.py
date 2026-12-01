"""An S3 bucket in memory, answering the calls a captures folder makes as boto3's S3 client does.

Every call is checked against botocore's own S3 model (botocore 1.42, offline), so a parameter the real client would
refuse fails the test. Listing answers `page` entries at a time, so a reader that takes one page sees too little."""
from __future__ import annotations

import io
from pathlib import Path

from botocore.exceptions import ClientError
from botocore.session import get_session
from botocore.validate import ParamValidator

MODEL = get_session().get_service_model("s3")


def valid(operation: str, params: dict) -> None:
    report = ParamValidator().validate(params, MODEL.operation_model(operation).input_shape)
    if report.has_errors():
        raise AssertionError(report.generate_report())


class Bucket:
    def __init__(self, objects: dict[str, bytes] | None = None, page: int = 1):
        self.objects, self.page, self.lists = dict(objects or {}), page, 0

    def list_objects_v2(self, **params):
        valid("ListObjectsV2", params)
        self.lists += 1
        prefix, delimiter = params.get("Prefix", ""), params.get("Delimiter")
        entries = set()
        for key in self.objects:
            if key.startswith(prefix):
                rest = key[len(prefix):]
                entries.add(("prefix", prefix + rest.split(delimiter, 1)[0] + delimiter)
                            if delimiter and delimiter in rest else ("key", key))
        ordered = sorted(entries, key=lambda entry: entry[1])
        start = int(params.get("ContinuationToken", "0"))
        shown = ordered[start:start + self.page]
        answer = {"CommonPrefixes": [{"Prefix": name} for kind, name in shown if kind == "prefix"],
                  "Contents": [{"Key": name} for kind, name in shown if kind == "key"],
                  "IsTruncated": start + self.page < len(ordered)}
        if answer["IsTruncated"]:
            answer["NextContinuationToken"] = str(start + self.page)
        return answer

    def get_object(self, **params):
        valid("GetObject", params)
        if params["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}, "ResponseMetadata": {"HTTPStatusCode": 404}}, "GetObject")
        return {"Body": io.BytesIO(self.objects[params["Key"]]), "ContentLength": len(self.objects[params["Key"]])}

    def put_object(self, **params):
        valid("PutObject", params)
        if params.get("IfNoneMatch") == "*" and params["Key"] in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}, "ResponseMetadata": {"HTTPStatusCode": 412}},
                              "PutObject")
        body = params["Body"]
        self.objects[params["Key"]] = body if isinstance(body, bytes) else body.read()
        return {}

    def upload_file(self, Filename, Bucket, Key, ExtraArgs=None, Callback=None, Config=None):
        valid("PutObject", {"Bucket": Bucket, "Key": Key, **(ExtraArgs or {})})
        self.objects[Key] = Path(Filename).read_bytes()
