"""Serves `claude-plan/<model>` from `claude_plan.ask`.

The gateway loads it as `claude_plan_handler.handler` (litellm.yaml `custom_provider_map`); `gateway.py up` puts this
folder on its path.
"""

import asyncio
import time

from litellm import CustomLLM
from litellm.llms.custom_llm import CustomLLMError
from litellm.types.utils import Usage

from claude_plan import Refused, ask


class ClaudePlan(CustomLLM):
    async def acompletion(self, model, messages, model_response, optional_params, **kwargs):
        try:
            reply = await asyncio.to_thread(
                ask, model, messages, optional_params.get("tools"), optional_params.get("tool_choice"),
                optional_params.get("response_format"), optional_params.get("reasoning_effort"), time.monotonic())
        except Refused as refused:
            raise CustomLLMError(status_code=refused.status, message=str(refused)) from None
        choice = model_response.choices[0]
        choice.message.content = reply["content"]
        if reply["tool_calls"]:
            choice.message.tool_calls = reply["tool_calls"]
            choice.finish_reason = "tool_calls"
        else:
            choice.finish_reason = "stop"
        model_response.model = model
        model_response.usage = Usage(prompt_tokens=reply["tokens_in"], completion_tokens=reply["tokens_out"],
                                     total_tokens=reply["tokens_in"] + reply["tokens_out"])
        return model_response


handler = ClaudePlan()
