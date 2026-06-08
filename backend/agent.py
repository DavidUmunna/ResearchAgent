"""agent.py — Groq tool-calling research agent."""
from __future__ import annotations

import asyncio
import json
from typing import AsyncIterator

from groq import AsyncGroq, APIStatusError

from tools.web_search import search_web, fetch_page
from tools.file_reader import read_file, list_uploaded_files
from tools.pdf_parser import extract_pdf_text
from tools.rag import query_documents

client = AsyncGroq()  # reads GROQ_API_KEY from environment

# ---------------------------------------------------------------------------
# Tool schemas sent to GPT-4o
# ---------------------------------------------------------------------------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": (
                "Search the web using DuckDuckGo and return a list of relevant results "
                "(title, URL, snippet). Use this to find current information."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query."},
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of results to return (default 5).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_page",
            "description": (
                "Fetch and read the full plain-text content of a webpage given its URL. "
                "Use after search_web to get detailed content from a specific result."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The URL to fetch."},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_uploaded_files",
            "description": "List all files the user has uploaded to the research assistant.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the text content of an uploaded plain-text file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Name of the uploaded file."},
                },
                "required": ["filename"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_pdf_text",
            "description": "Extract and read text from an uploaded PDF file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Name of the uploaded PDF file."},
                },
                "required": ["filename"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_documents",
            "description": (
                "Semantically search the user's uploaded documents and return "
                "the most relevant passages for a given query. "
                "Use this instead of read_file when the document is large or "
                "you only need specific information."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to look for."},
                    "filename": {"type": "string", "description": "Limit search to one file (optional)."},
                    "n_results": {"type": "integer", "description": "Number of passages to return (default 5)."},
                },
                "required": ["query"],
            },
        },
    },
]

SYSTEM_PROMPT = """You are an expert AI research assistant. Your job is to help users
research topics thoroughly by searching the web, reading web pages, and analysing
documents the user uploads (text files and PDFs).

Guidelines:
- Always search the web when you need current or factual information.
- After searching, fetch the most relevant pages to get detailed content.
- When a user mentions a file they've uploaded, use query_documents (semantic search) before read_file or extract_pdf_text.
- Synthesise information from multiple sources into a clear, structured answer.
- Cite your sources with URLs where possible.
- Be concise yet thorough. Use markdown formatting in your responses.
- For user-uploaded files, prefer query_documents over read_file unless you need the complete text. query_documents retrieves only the most relevant passages, saving context space.
"""

# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------
def _dispatch_tool(name: str, args: dict, upload_dir: str | None = None, user_id: int | None = None) -> str:
    if name == "search_web":
        results = search_web(**args)
        return json.dumps(results, ensure_ascii=False)
    if name == "fetch_page":
        return fetch_page(**args)
    if name == "list_uploaded_files":
        return json.dumps(list_uploaded_files(upload_dir=upload_dir))
    if name == "read_file":
        return read_file(**args, upload_dir=upload_dir)
    if name == "extract_pdf_text":
        return extract_pdf_text(**args, upload_dir=upload_dir)
    if name == "query_documents":
        if user_id is None:
            return json.dumps({"error": "user_id required for query_documents"})
        return json.dumps(query_documents(user_id=user_id, **args), ensure_ascii=False)
    return f"[Unknown tool: {name}]"


# ---------------------------------------------------------------------------
# Streaming agent loop
# ---------------------------------------------------------------------------
async def run_agent(messages: list[dict], upload_dir: str | None = None, user_id: int | None = None) -> AsyncIterator[str]:
    """
    Run the tool-calling loop and yield Server-Sent Event chunks.
    Each yielded string is a plain text delta or a JSON tool-use event.
    upload_dir: per-user upload directory; falls back to the shared default if None.
    user_id: ID of the current user for document queries.
    """
    conversation = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    max_iterations = 8

    for _iteration in range(max_iterations):
        # Retry once if Groq fails to generate a valid tool call (failed_generation).
        content_parts: list[str] = []
        tool_calls_raw: dict[int, dict] = {}  # index → {id, name, arguments}

        for _attempt in range(2):
            content_parts = []
            tool_calls_raw = {}
            try:
                stream = await client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=conversation,
                    tools=TOOLS,
                    tool_choice="auto",
                    parallel_tool_calls=False,
                    stream=True,
                )

                # Collect the streamed response
                role = "assistant"

                async for chunk in stream:
                    delta = chunk.choices[0].delta if chunk.choices else None
                    if delta is None:
                        continue

                    # Stream text content to the client
                    if delta.content:
                        content_parts.append(delta.content)
                        yield json.dumps({'type': 'text', 'content': delta.content})

                    # Accumulate tool call fragments
                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx not in tool_calls_raw:
                                tool_calls_raw[idx] = {"id": "", "name": "", "arguments": ""}
                            if tc.id:
                                tool_calls_raw[idx]["id"] = tc.id
                            if tc.function:
                                if tc.function.name:
                                    tool_calls_raw[idx]["name"] += tc.function.name
                                if tc.function.arguments:
                                    tool_calls_raw[idx]["arguments"] += tc.function.arguments

                break  # success — exit retry loop

            except (APIStatusError, Exception) as err:
                if _attempt == 0 and "failed_generation" in str(err):
                    continue  # retry once on malformed tool call
                yield json.dumps({'type': 'text', 'content': '\n\n[Request failed. Please rephrase your query.]'})
                yield json.dumps({'type': 'done'})
                return

        full_content = "".join(content_parts)
        assistant_msg: dict = {"role": role, "content": full_content or None}

        # If no tool calls were made, we're done
        if not tool_calls_raw:
            conversation.append(assistant_msg)
            yield json.dumps({'type': 'done'})
            return

        # Safety: if we've hit the iteration cap, stop
        if _iteration == max_iterations - 1:
            yield json.dumps({'type': 'text', 'content': '\n\n[Max tool iterations reached. Summarising what was found so far.]'})
            yield json.dumps({'type': 'done'})
            return

        # Attach structured tool_calls to the assistant message
        tool_calls_list = []
        for idx in sorted(tool_calls_raw):
            tc = tool_calls_raw[idx]
            tool_calls_list.append(
                {
                    "id": tc["id"],
                    "type": "function",
                    "function": {"name": tc["name"], "arguments": tc["arguments"]},
                }
            )
        assistant_msg["tool_calls"] = tool_calls_list
        conversation.append(assistant_msg)

        # Execute each tool and append results
        for tc in tool_calls_list:
            fn_name = tc["function"]["name"]
            try:
                fn_args = json.loads(tc["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                fn_args = {}

            # Notify the client which tool is running
            yield json.dumps({'type': 'tool_call', 'tool': fn_name, 'args': fn_args})

            result = await asyncio.to_thread(_dispatch_tool, fn_name, fn_args, upload_dir, user_id)

            conversation.append(
                {"role": "tool", "tool_call_id": tc["id"], "content": result}
            )
