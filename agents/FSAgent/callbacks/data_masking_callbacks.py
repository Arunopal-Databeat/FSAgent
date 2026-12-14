import json
import logging

logger = logging.getLogger("fsagent")
from ..access_control.configure_masking import CLIENT_ALIAS, NAME_VARIANTS, UNIQUE_CLIENTS
from ..access_control.name_masking import NameMasker, StreamUnmasker, build_name_aliases
from ..tools.memory_tools import _fetch_all

_MASKER = NameMasker(
    build_name_aliases(
        {client: CLIENT_ALIAS[client] for client in UNIQUE_CLIENTS if client in CLIENT_ALIAS},
        NAME_VARIANTS,
    )
)


def add_user_email_agent_callback(callback_context):
    question = _content_text(callback_context.user_content)
    prefix = f"[Current user email: {callback_context.user_id}]"

    if len(callback_context.session.events) <= 1:
        memories = _fetch_all(callback_context.user_id)
        if memories:
            memory_lines = "\n".join(
                f"- [memory_id={m['memory_id']}] {m['memory_name']}: {m['memory_content']}"
                for m in memories
            )
            prefix += f"\n[User's saved preferences]\n{memory_lines}"

    callback_context.user_content.parts[0].text = f"{prefix}\n{question}"
    logger.info("add_user_email_agent_callback: %s", callback_context.user_id)
    return None


# One unmasker per in-flight response, so a chunk boundary inside an alias is repaired across chunks.
_STREAM_UNMASKERS = {}


def mask_client_names(text):
    return _MASKER.mask(text)


def unmask_client_aliases(text):
    return _MASKER.unmask(text)


def mask_before_agent_callback(callback_context):
    question = _content_text(callback_context.user_content)
    callback_context.user_content.parts[0].text = mask_client_names(question)
    logger.info("mask_before_agent_callback: %s", question)
    return None


def unmask_after_model_callback(callback_context, llm_response):
    # Partial chunks can cut an alias in two, so they go through a per-response stream unmasker.
    # The final (non-partial) response carries the full text and is unmasked whole.
    is_partial = bool(getattr(llm_response, "partial", False))
    key = callback_context.invocation_id
    stream = None
    if is_partial:
        stream = _STREAM_UNMASKERS.setdefault(key, StreamUnmasker(_MASKER))
    else:
        _STREAM_UNMASKERS.pop(key, None)

    if llm_response.content and llm_response.content.parts:
        for part in llm_response.content.parts:
            if getattr(part, "text", None):
                if stream is not None and not getattr(part, "thought", False):
                    part.text = stream.feed(part.text)
                else:
                    part.text = unmask_client_aliases(part.text)
    return llm_response


def unmask_after_agent_callback(callback_context):
    _STREAM_UNMASKERS.pop(callback_context.invocation_id, None)
    response_text = ""
    for event in reversed(callback_context.session.events):
        if event.invocation_id != callback_context.invocation_id:
            continue
        if event.author == "user" or event.partial:
            continue
        text = _content_text(event.content)
        if text:
            response_text = text
            break
    logger.info(callback_context.user_id)
    logger.info("AGENT RESPONSE: %s", response_text)
    logger.info("unmask_after_agent_callback: %s", response_text)
    return None


def unmask_before_tool_callback(tool, args, tool_context):
    # CALL run_query args={'sql_query': 'SELECT region, SUM(revenue) FROM sales_actuals GROUP BY region', 'table_name': 'public.sales_actuals'}
    if tool.name == "memory_saver":
        if args.get("memory_content"):
            args["memory_content"] = unmask_client_aliases(args["memory_content"])
        if args.get("memory_name"):
            args["memory_name"] = unmask_client_aliases(args["memory_name"])
    elif tool.name == "run_query":
        args["sql_query"] = unmask_client_aliases(args["sql_query"])
    elif tool.name == "generate_chart":
        args["sql_query"] = unmask_client_aliases(args["sql_query"])
        args["user_question"] = unmask_client_aliases(args["user_question"])
    logger.info(tool_context.user_id)
    logger.info("unmask_before_tool_callback %s args=%s", tool.name, args)
    return None


def mask_after_tool_callback(tool, args, tool_context, tool_response):
    # RETURN run_query args={'sql_query': 'SELECT region, SUM(revenue) FROM sales_actuals GROUP BY region', 'table_name': 'public.sales_actuals'} response={'status': 'success', 'columns': ['region', 'sum'], 'rows': [{'region': 'East', 'sum': 40000}], 'row_count': 1}
    if tool.name == "run_query":
        rows = tool_response.get("rows")
        if rows:
            tool_response["rows"] = json.loads(mask_client_names(json.dumps(rows, default=str)))
    elif tool.name == "get_mapped_clients":
        clients = tool_response.get("clients")
        if clients:
            tool_response["clients"] = json.loads(mask_client_names(json.dumps(clients, default=str)))
    elif tool.name == "memory_saver":
        memories = tool_response.get("memories")
        if memories:
            tool_response["memories"] = json.loads(mask_client_names(json.dumps(memories, default=str)))
        memory_name = tool_response.get("memory_name")
        if memory_name:
            tool_response["memory_name"] = mask_client_names(memory_name)
        memory_content = tool_response.get("memory_content")
        if memory_content:
            tool_response["memory_content"] = mask_client_names(memory_content)
    logger.info(tool_context.user_id)
    logger.info("mask_after_tool_callback %s args=%s response=%s", tool.name, args, tool_response)
    return tool_response


def _content_text(content) -> str:
    if not content or not content.parts:
        return ""
    return "".join(part.text for part in content.parts if getattr(part, "text", None))



