"""Keeps each call the gateway passes, success or failure, as one line of counts in usage.jsonl (`gateway.usage_row`).

The gateway loads it as `usage_record.record` (litellm.yaml `callbacks`); `gateway.py up` puts this folder on its path.
"""

import json

import litellm
from litellm.integrations.custom_logger import CustomLogger

from gateway import USAGE, usage_row


class Record(CustomLogger):
    def keep(self, kwargs: dict) -> None:
        payload = kwargs.get("standard_logging_object")
        if payload:
            with USAGE.open("a") as kept:
                kept.write(json.dumps(usage_row(payload, litellm.model_cost)) + "\n")

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        self.keep(kwargs)

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        self.keep(kwargs)


record = Record()
