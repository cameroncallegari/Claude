import os
import sys
import anthropic
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.text import Text
from rich.spinner import Spinner
from rich.live import Live
from rich import print as rprint

from config import MODEL, MAX_TOKENS, SYSTEM_PROMPT
from tools import ALL_TOOLS
from memory import history_append, history_load

console = Console()

_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            console.print(
                Panel(
                    "[red]ANTHROPIC_API_KEY not set.[/red]\n\n"
                    "Run: [cyan]export ANTHROPIC_API_KEY='your-key-here'[/cyan]\n"
                    "Get a key at: [link=https://console.anthropic.com]console.anthropic.com[/link]",
                    title="[red]Missing API Key[/red]",
                    border_style="red",
                )
            )
            sys.exit(1)
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def _render_tool_call(name: str, input_data: dict) -> None:
    tool_colors = {
        "bash": "yellow",
        "read_file": "cyan",
        "write_file": "green",
        "web_fetch": "blue",
        "remember": "magenta",
        "recall": "magenta",
        "forget": "magenta",
    }
    color = tool_colors.get(name, "white")
    args_preview = ", ".join(
        f"{k}={repr(v)[:60]}" for k, v in input_data.items()
    )
    console.print(f"  [dim]▶ [{color}]{name}[/{color}]({args_preview})[/dim]")


def _render_tool_result(name: str, result: str) -> None:
    preview = result.strip()[:300]
    if len(result.strip()) > 300:
        preview += "…"
    console.print(f"  [dim]◀ {preview}[/dim]")


def run_agent(goal: str, show_thinking: bool = False) -> str:
    client = get_client()
    history = history_load()

    history.append({"role": "user", "content": goal})
    history_append("user", goal)

    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "adaptive", "display": "summarized" if show_thinking else "omitted"},
        system=SYSTEM_PROMPT,
        tools=ALL_TOOLS,
        messages=history,
    )

    final_text = ""

    for message in runner:
        for block in message.content:
            if block.type == "thinking" and show_thinking and block.thinking:
                console.print(
                    Panel(
                        Text(block.thinking, style="italic dim"),
                        title="[dim]💭 Thinking[/dim]",
                        border_style="dim",
                        padding=(0, 1),
                    )
                )
            elif block.type == "tool_use":
                _render_tool_call(block.name, block.input)
            elif block.type == "text" and block.text:
                # The last non-empty text block across all iterations is the final answer
                final_text = block.text

        # Print intermediate tool results from beta message content
        if hasattr(message, "content"):
            for block in message.content:
                if hasattr(block, "type") and block.type == "tool_result":
                    _render_tool_result("", str(block.content)[:300])

    # Display the final response
    if final_text:
        console.print(
            Panel(
                Markdown(final_text),
                title="[bold green]🤖 Agent Response[/bold green]",
                border_style="green",
                padding=(1, 2),
            )
        )
        # Save to history
        history_append("assistant", final_text)

    return final_text


def stream_agent(goal: str, show_thinking: bool = False) -> str:
    """Stream agent output token by token using the manual loop + streaming."""
    client = get_client()
    history = history_load()

    history.append({"role": "user", "content": goal})
    history_append("user", goal)

    messages = list(history)
    final_text = ""
    iteration = 0

    while True:
        iteration += 1
        accumulated_text = ""
        tool_calls_this_turn: list[dict] = []
        tool_results: list[dict] = []
        all_content_blocks: list = []
        stop_reason = None

        console.print()
        with console.status("[dim]Thinking...[/dim]", spinner="dots"):
            # Use streaming for real-time output
            with client.messages.stream(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                thinking={
                    "type": "adaptive",
                    "display": "summarized" if show_thinking else "omitted",
                },
                system=SYSTEM_PROMPT,
                tools=[
                    {
                        "name": t.__name__,
                        "description": t.__doc__ or "",
                        "input_schema": _extract_schema(t),
                    }
                    for t in ALL_TOOLS
                ],
                messages=messages,
            ) as stream:
                # Track content blocks as they stream
                current_block_type = None
                current_block_index = None
                printing_text = False

                for event in stream:
                    if event.type == "content_block_start":
                        current_block_type = event.content_block.type
                        current_block_index = event.index
                        if current_block_type == "text":
                            if not printing_text:
                                console.print("[bold green]🤖[/bold green] ", end="")
                                printing_text = True
                        elif current_block_type == "tool_use":
                            pass
                        elif current_block_type == "thinking" and show_thinking:
                            console.print("[dim]💭 [/dim]", end="")

                    elif event.type == "content_block_delta":
                        if event.delta.type == "text_delta":
                            console.print(event.delta.text, end="")
                            accumulated_text += event.delta.text
                        elif event.delta.type == "thinking_delta" and show_thinking:
                            console.print(
                                f"[dim]{event.delta.thinking}[/dim]", end=""
                            )
                        elif event.delta.type == "input_json_delta":
                            pass  # tool input being assembled

                    elif event.type == "content_block_stop":
                        if current_block_type == "text" and printing_text:
                            console.print()
                            printing_text = False

                final_message = stream.get_final_message()
                stop_reason = final_message.stop_reason
                all_content_blocks = final_message.content

        if accumulated_text:
            final_text = accumulated_text

        # Collect tool use blocks
        for block in all_content_blocks:
            if hasattr(block, "type") and block.type == "tool_use":
                tool_calls_this_turn.append(
                    {"id": block.id, "name": block.name, "input": block.input}
                )

        if stop_reason != "tool_use" or not tool_calls_this_turn:
            break

        # Execute tool calls
        for call in tool_calls_this_turn:
            _render_tool_call(call["name"], call["input"])
            result = _dispatch_tool(call["name"], call["input"])
            _render_tool_result(call["name"], result)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "content": result,
                }
            )

        # Build content list for assistant turn (preserve all blocks)
        assistant_content = []
        for block in all_content_blocks:
            if block.type == "text":
                assistant_content.append({"type": "text", "text": block.text})
            elif block.type == "thinking":
                assistant_content.append(
                    {
                        "type": "thinking",
                        "thinking": block.thinking,
                        "signature": block.signature,
                    }
                )
            elif block.type == "tool_use":
                assistant_content.append(
                    {
                        "type": "tool_use",
                        "id": block.id,
                        "name": block.name,
                        "input": block.input,
                    }
                )

        messages.append({"role": "assistant", "content": assistant_content})
        messages.append({"role": "user", "content": tool_results})

    if final_text:
        history_append("assistant", final_text)

    return final_text


def _extract_schema(tool_fn) -> dict:
    """Extract JSON schema from a beta_tool decorated function."""
    import inspect
    sig = inspect.signature(tool_fn)
    props = {}
    required = []
    doc = tool_fn.__doc__ or ""

    # Parse Args section from docstring
    arg_docs = {}
    in_args = False
    for line in doc.splitlines():
        stripped = line.strip()
        if stripped == "Args:":
            in_args = True
            continue
        if in_args:
            if stripped and not stripped.startswith(" ") and stripped.endswith(":"):
                in_args = False
            elif ": " in stripped:
                arg_name, arg_desc = stripped.split(": ", 1)
                arg_docs[arg_name.strip()] = arg_desc.strip()

    for name, param in sig.parameters.items():
        if name == "self":
            continue
        annotation = param.annotation
        py_to_json = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
        }
        json_type = py_to_json.get(annotation, "string")
        prop = {"type": json_type}
        if name in arg_docs:
            prop["description"] = arg_docs[name]
        props[name] = prop
        if param.default is inspect.Parameter.empty:
            required.append(name)

    return {"type": "object", "properties": props, "required": required}


def _dispatch_tool(name: str, inputs: dict):
    """Call the named tool function with given inputs."""
    tool_map = {t.__name__: t for t in ALL_TOOLS}
    fn = tool_map.get(name)
    if fn is None:
        return f"Unknown tool: {name}"
    try:
        return fn(**inputs)
    except Exception as e:
        return f"Tool error: {e}"
