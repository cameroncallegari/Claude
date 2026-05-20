#!/usr/bin/env python3
"""
Self-Prompting AI — Interactive Terminal Interface
Run: python main.py
"""

import sys
import os
import argparse
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.text import Text
from rich.table import Table
from rich import print as rprint

console = Console()

BANNER = """
[bold cyan]╔═══════════════════════════════════════════════════════════╗[/bold cyan]
[bold cyan]║[/bold cyan]  [bold white]🤖 Self-Prompting AI[/bold white]  [dim]powered by Claude Opus 4.7[/dim]        [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]  [dim]Autonomous. Persistent. Tool-enabled.[/dim]                  [bold cyan]║[/bold cyan]
[bold cyan]╚═══════════════════════════════════════════════════════════╝[/bold cyan]
"""

HELP_TEXT = """
[bold]Commands:[/bold]

  [cyan]/think[/cyan]       Toggle extended thinking display (shows reasoning)
  [cyan]/stream[/cyan]      Toggle streaming mode (live token output)
  [cyan]/memory[/cyan]      Show all items in long-term memory
  [cyan]/history[/cyan]     Show recent conversation history
  [cyan]/clear[/cyan]       Clear conversation history (memory is kept)
  [cyan]/reset[/cyan]       Clear both history and all memory
  [cyan]/goal <task>[/cyan] Run a specific one-shot goal and exit
  [cyan]/help[/cyan]        Show this help message
  [cyan]/quit[/cyan]        Exit the program

[bold]Tips:[/bold]
  • The AI remembers things across sessions via [cyan]/memory[/cyan]
  • It will autonomously propose and take follow-up actions
  • Use [cyan]/think[/cyan] to see the AI's reasoning process
  • Long tasks automatically use tools (bash, web, file I/O)
"""


def show_banner():
    console.print(BANNER)


def show_help():
    console.print(Panel(HELP_TEXT, title="[bold]Help[/bold]", border_style="cyan", padding=(1, 2)))


def show_memory():
    from memory import memory_read
    result = memory_read(None)
    console.print(
        Panel(
            result,
            title="[bold magenta]📚 Long-Term Memory[/bold magenta]",
            border_style="magenta",
            padding=(1, 2),
        )
    )


def show_history():
    from memory import history_load
    history = history_load()
    if not history:
        console.print("[dim]No conversation history.[/dim]")
        return

    table = Table(show_header=True, header_style="bold", border_style="dim", show_lines=True)
    table.add_column("Role", style="cyan", width=10)
    table.add_column("Content", overflow="fold")

    for turn in history[-20:]:  # show last 20 turns
        role = turn["role"].upper()
        content = turn["content"]
        if isinstance(content, list):
            # Extract text from content blocks
            texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
            content = " ".join(texts)
        preview = str(content)[:200]
        if len(str(content)) > 200:
            preview += "…"
        color = "green" if role == "ASSISTANT" else "blue"
        table.add_row(f"[{color}]{role}[/{color}]", preview)

    console.print(Panel(table, title="[bold]Recent History[/bold]", border_style="dim"))


def clear_history():
    from config import HISTORY_FILE
    if HISTORY_FILE.exists():
        HISTORY_FILE.write_text('{"messages": []}')
    console.print("[dim]Conversation history cleared.[/dim]")


def reset_all():
    from config import HISTORY_FILE, MEMORY_FILE
    if HISTORY_FILE.exists():
        HISTORY_FILE.write_text('{"messages": []}')
    if MEMORY_FILE.exists():
        MEMORY_FILE.write_text('{}')
    console.print("[yellow]History and memory cleared.[/yellow]")


def run_interactive(stream_mode: bool = True, show_thinking: bool = False):
    show_banner()
    console.print("[dim]Type your goal or command. /help for commands.[/dim]\n")

    try:
        from prompt_toolkit import prompt as pt_prompt
        from prompt_toolkit.history import FileHistory
        from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
        history_file = Path.home() / ".self_prompting_ai" / "input_history.txt"
        history_file.parent.mkdir(parents=True, exist_ok=True)
        use_prompt_toolkit = True
    except ImportError:
        use_prompt_toolkit = False

    while True:
        try:
            if use_prompt_toolkit:
                user_input = pt_prompt(
                    "You → ",
                    history=FileHistory(str(history_file)),
                    auto_suggest=AutoSuggestFromHistory(),
                ).strip()
            else:
                user_input = input("You → ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye.[/dim]")
            break

        if not user_input:
            continue

        # Handle commands
        if user_input.lower() in ("/quit", "/exit", "/q"):
            console.print("[dim]Goodbye.[/dim]")
            break
        elif user_input.lower() == "/help":
            show_help()
        elif user_input.lower() == "/memory":
            show_memory()
        elif user_input.lower() == "/history":
            show_history()
        elif user_input.lower() == "/clear":
            clear_history()
        elif user_input.lower() == "/reset":
            reset_all()
        elif user_input.lower() == "/think":
            show_thinking = not show_thinking
            state = "[green]ON[/green]" if show_thinking else "[red]OFF[/red]"
            console.print(f"[dim]Thinking display: {state}[/dim]")
        elif user_input.lower() == "/stream":
            stream_mode = not stream_mode
            state = "[green]ON[/green]" if stream_mode else "[red]OFF[/red]"
            console.print(f"[dim]Streaming mode: {state}[/dim]")
        elif user_input.lower().startswith("/goal "):
            goal = user_input[6:].strip()
            if goal:
                _run_goal(goal, stream_mode, show_thinking)
        elif user_input.startswith("/"):
            console.print(f"[red]Unknown command:[/red] {user_input}. Type [cyan]/help[/cyan] for commands.")
        else:
            _run_goal(user_input, stream_mode, show_thinking)


def _run_goal(goal: str, stream_mode: bool, show_thinking: bool):
    from agent import stream_agent, run_agent
    try:
        if stream_mode:
            stream_agent(goal, show_thinking=show_thinking)
        else:
            run_agent(goal, show_thinking=show_thinking)
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/yellow]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


def main():
    parser = argparse.ArgumentParser(
        description="Self-Prompting AI — Autonomous Claude agent for Mac",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                          # Interactive mode
  python main.py --goal "summarize my downloads folder"
  python main.py --think                  # Show reasoning
  python main.py --no-stream              # Disable streaming
        """,
    )
    parser.add_argument("--goal", "-g", type=str, help="Run a one-shot goal and exit")
    parser.add_argument("--think", "-t", action="store_true", help="Show thinking/reasoning")
    parser.add_argument("--no-stream", action="store_true", help="Disable streaming (use tool_runner)")
    args = parser.parse_args()

    stream_mode = not args.no_stream

    if args.goal:
        # One-shot mode
        _run_goal(args.goal, stream_mode=stream_mode, show_thinking=args.think)
    else:
        # Interactive REPL
        run_interactive(stream_mode=stream_mode, show_thinking=args.think)


if __name__ == "__main__":
    main()
