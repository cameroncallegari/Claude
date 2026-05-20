import subprocess
import urllib.request
import urllib.error
import os
from anthropic import beta_tool
from memory import memory_read, memory_write, memory_delete

BASH_TIMEOUT = 30  # seconds


@beta_tool
def bash(command: str) -> str:
    """Execute a bash command on the Mac and return stdout + stderr.

    Args:
        command: The shell command to run. Runs in a subprocess with a 30-second timeout.
                 Supports pipes, redirects, and multi-line scripts.
    """
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=BASH_TIMEOUT,
            env={**os.environ, "TERM": "xterm-256color"},
        )
        output = ""
        if result.stdout:
            output += result.stdout
        if result.stderr:
            output += f"\n[stderr]\n{result.stderr}"
        if not output.strip():
            output = f"(exit code {result.returncode})"
        return output[:8000]  # cap at 8K chars
    except subprocess.TimeoutExpired:
        return f"Command timed out after {BASH_TIMEOUT}s."
    except Exception as e:
        return f"Error running command: {e}"


@beta_tool
def read_file(path: str) -> str:
    """Read the contents of a file at the given path.

    Args:
        path: Absolute or relative path to the file to read. Use ~ for home directory.
    """
    try:
        expanded = os.path.expanduser(path)
        with open(expanded, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(32000)  # cap at 32K chars
        return content
    except FileNotFoundError:
        return f"File not found: {path}"
    except PermissionError:
        return f"Permission denied: {path}"
    except Exception as e:
        return f"Error reading file: {e}"


@beta_tool
def write_file(path: str, content: str) -> str:
    """Write content to a file, creating parent directories as needed.

    Args:
        path: Absolute or relative path where the file should be written.
        content: The text content to write to the file.
    """
    try:
        expanded = os.path.expanduser(path)
        os.makedirs(os.path.dirname(expanded) or ".", exist_ok=True)
        with open(expanded, "w", encoding="utf-8") as f:
            f.write(content)
        size = len(content.encode())
        return f"Written {size} bytes to {path}"
    except PermissionError:
        return f"Permission denied: {path}"
    except Exception as e:
        return f"Error writing file: {e}"


@beta_tool
def web_fetch(url: str) -> str:
    """Fetch the text content of a webpage or URL.

    Args:
        url: The full URL to fetch (must start with http:// or https://).
             Returns the first 16KB of the response body.
    """
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "SelfPromptingAI/1.0 (macOS)"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            charset = "utf-8"
            ct = resp.headers.get("Content-Type", "")
            if "charset=" in ct:
                charset = ct.split("charset=")[-1].strip()
            body = resp.read(16384).decode(charset, errors="replace")
        return body
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}: {e.reason}"
    except urllib.error.URLError as e:
        return f"URL error: {e.reason}"
    except Exception as e:
        return f"Fetch error: {e}"


@beta_tool
def remember(key: str, value: str) -> str:
    """Permanently store a fact, preference, or piece of information in long-term memory.

    Args:
        key: A short descriptive key for this memory (e.g. 'user_name', 'preferred_language').
        value: The information to remember. Can be any text.
    """
    return memory_write(key, value)


@beta_tool
def recall(key: str) -> str:
    """Retrieve a specific item from long-term memory, or list all memories if no key given.

    Args:
        key: The key to look up. Pass 'ALL' to list every stored memory.
    """
    if key.upper() == "ALL":
        return memory_read(None)
    return memory_read(key)


@beta_tool
def forget(key: str) -> str:
    """Delete a specific item from long-term memory.

    Args:
        key: The memory key to delete.
    """
    return memory_delete(key)


ALL_TOOLS = [bash, read_file, write_file, web_fetch, remember, recall, forget]
