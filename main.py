"""Terminal AI agent that clones the Scaler Academy landing page.

The agent follows a structured START -> THINK -> TOOL -> OBSERVE -> OUTPUT loop
and uses Groq's OpenAI-compatible API through the `openai` client.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import textwrap
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from tools import (
    create_file,
    create_folder,
    execute_shell_command,
    read_file,
    write_to_file,
)


PROJECT_ROOT = Path(__file__).resolve().parent
PROMPT_PATH = PROJECT_ROOT / "prompts" / "scaler_prompt.txt"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_INDEX = OUTPUT_DIR / "index.html"
SCALER_URL = "https://www.scaler.com/academy/"
MAX_STEPS = int(os.getenv("MAX_AGENT_STEPS", "15"))
DEFAULT_START_TASK = textwrap.dedent(
    """
    Clone the Scaler Academy landing page in output/ with a production-like frontend.
    Requirements:
    - Follow START -> THINK -> TOOL -> OBSERVE -> OUTPUT in JSON.
    - Inspect Scaler structure first.
    - Build/refine in multiple steps.
    - Ensure output/index.html has semantic header, hero section, and footer.
    - Ensure output/style.css includes responsive modern styling with media queries.
    - Ensure output/script.js adds meaningful interactivity.
    - Save files to output and only mark done when quality checks pass.
    """
).strip()


@dataclass
class AgentResponse:
    phase: str
    summary: str
    tool_name: str | None = None
    tool_args: dict[str, Any] | None = None
    message: str | None = None
    done: bool = False


def load_system_prompt() -> str:
    prompt_text = PROMPT_PATH.read_text(encoding="utf-8")
    runtime_context = textwrap.dedent(
        f"""
        Runtime context:
        - Project root: {PROJECT_ROOT}
        - Output folder: {OUTPUT_DIR}
        - Primary page to open after completion: {OUTPUT_INDEX}
        - Reference URL: {SCALER_URL}
        - Tool names: create_folder, create_file, write_to_file, read_file, execute_shell_command
        - Keep responses as valid JSON only.
        """
    ).strip()
    return f"{prompt_text}\n\n{runtime_context}"


def build_client() -> OpenAI:
    api_key = os.getenv("API_KEY")
    if not api_key:
        raise RuntimeError("Missing API_KEY in .env")

    base_url = os.getenv("BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    return OpenAI(api_key=api_key, base_url=base_url)


def extract_json_payload(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    # Fast path: the model already returned plain JSON.
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: find the first JSON object in the text and decode it.
    first_brace = cleaned.find("{")
    if first_brace == -1:
        raise ValueError(f"Model response did not contain a JSON object: {raw_text}")

    try:
        decoder = json.JSONDecoder()
        parsed, _ = decoder.raw_decode(cleaned[first_brace:])
        if not isinstance(parsed, dict):
            raise ValueError(f"Model JSON payload must be an object: {raw_text}")
        return parsed
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Failed to parse JSON from model response: {exc}") from exc


def normalize_response(payload: dict[str, Any]) -> AgentResponse:
    tool_block = payload.get("tool") if isinstance(payload.get("tool"), dict) else {}
    tool_args = tool_block.get("arguments", {}) if isinstance(tool_block.get("arguments", {}), dict) else {}
    return AgentResponse(
        phase=str(payload.get("phase", "THINK")).upper(),
        summary=str(payload.get("summary", "")).strip(),
        tool_name=tool_block.get("name"),
        tool_args=tool_args,
        message=payload.get("message"),
        done=bool(payload.get("done", False)),
    )


def _tool_error(tool_name: str, reason: str, received_args: dict[str, Any]) -> str:
    payload = {
        "ok": False,
        "tool": tool_name,
        "error": reason,
        "received_arguments": received_args,
    }
    return json.dumps(payload)


def _extract_shell_command(tool_args: dict[str, Any]) -> str | None:
    command = tool_args.get("command")
    if isinstance(command, str) and command.strip():
        return command.strip()

    for alias in ("cmd", "shell_command"):
        alias_value = tool_args.get(alias)
        if isinstance(alias_value, str) and alias_value.strip():
            return alias_value.strip()

    # Recover from common model mistake where URL is put under "key".
    key_value = tool_args.get("key")
    if isinstance(key_value, str) and key_value.startswith(("http://", "https://")):
        return f'curl -L -s "{key_value}" | head -n 120'

    return None


def _extract_path(tool_args: dict[str, Any]) -> str | None:
    for key in ("path", "file_path", "filepath", "filename", "key"):
        value = tool_args.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _extract_content(tool_args: dict[str, Any]) -> str:
    for key in ("content", "text", "data", "value"):
        if key in tool_args:
            value = tool_args.get(key)
            return value if isinstance(value, str) else str(value)
    return ""


def run_tool(tool_name: str, tool_args: dict[str, Any]) -> str:
    if tool_name == "create_folder":
        path = _extract_path(tool_args)
        if not path:
            return _tool_error(tool_name, "Missing required string argument: path", tool_args)
        return create_folder(path)

    if tool_name == "create_file":
        path = _extract_path(tool_args)
        if not path:
            return _tool_error(tool_name, "Missing required string argument: path", tool_args)
        content = _extract_content(tool_args)
        return create_file(path, content)

    if tool_name == "write_to_file":
        path = _extract_path(tool_args)
        if not path:
            return _tool_error(tool_name, "Missing required string argument: path", tool_args)
        content = _extract_content(tool_args)
        return write_to_file(path, content)

    if tool_name == "read_file":
        path = _extract_path(tool_args)
        if not path:
            return _tool_error(tool_name, "Missing required string argument: path", tool_args)
        return read_file(path)

    if tool_name == "execute_shell_command":
        command = _extract_shell_command(tool_args)
        if not command:
            return _tool_error(
                tool_name,
                "Missing required command. Use arguments.command as a shell command string.",
                tool_args,
            )

        cwd = tool_args.get("cwd")
        if cwd is not None and not isinstance(cwd, str):
            cwd = str(cwd)
        return execute_shell_command(command, cwd)

    return _tool_error(tool_name, "Unsupported tool", tool_args)


def print_step(label: str, content: str) -> None:
    print(f"\n[{label}] {content}")


def chat_completion(client: OpenAI, model: str, messages: list[dict[str, str]]) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.2,
    )
    return response.choices[0].message.content or "{}"


def open_final_browser_page() -> None:
    if OUTPUT_INDEX.exists():
        webbrowser.open_new_tab(OUTPUT_INDEX.as_uri())


def _validate_generated_output() -> list[str]:
    issues: list[str] = []

    index_path = OUTPUT_DIR / "index.html"
    css_path = OUTPUT_DIR / "style.css"
    js_path = OUTPUT_DIR / "script.js"

    if not index_path.exists():
        issues.append("Missing output/index.html")
    if not css_path.exists():
        issues.append("Missing output/style.css")
    if not js_path.exists():
        issues.append("Missing output/script.js")

    if issues:
        return issues

    index_content = index_path.read_text(encoding="utf-8", errors="ignore").lower()
    css_content = css_path.read_text(encoding="utf-8", errors="ignore").lower()
    js_content = js_path.read_text(encoding="utf-8", errors="ignore").lower()

    if "<header" not in index_content:
        issues.append("index.html must contain a semantic <header> section")
    if "hero" not in index_content:
        issues.append("index.html must include a hero section (id/class/text containing 'hero')")
    if "<footer" not in index_content:
        issues.append("index.html must contain a semantic <footer> section")

    if "@media" not in css_content:
        issues.append("style.css must include responsive media queries (@media)")
    if ":root" not in css_content:
        issues.append("style.css should define modern design variables in :root")

    if "addeventlistener" not in js_content:
        issues.append("script.js must include JavaScript interactivity (addEventListener)")

    return issues


def run_agent_for_task(client: OpenAI, model: str, task: str) -> None:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": load_system_prompt()},
        {"role": "user", "content": task},
    ]

    print_step("START", json.dumps({"task": task, "phase": "START"}, indent=2))

    for _ in range(MAX_STEPS):
        raw = chat_completion(client, model, messages)
        messages.append({"role": "assistant", "content": raw})

        try:
            payload = extract_json_payload(raw)
            response = normalize_response(payload)
        except (ValueError, json.JSONDecodeError) as exc:
            observation = json.dumps(
                {
                    "ok": False,
                    "error": "invalid_json_response",
                    "details": str(exc),
                }
            )
            print_step("OBSERVE", observation)
            messages.append(
                {
                    "role": "user",
                    "content": textwrap.dedent(
                        f"""
                        OBSERVE: {observation}

                        Your previous message was not valid JSON. Reply again with valid JSON only,
                        following the required phase schema.
                        """
                    ).strip(),
                }
            )
            continue

        print_step(response.phase, json.dumps(payload, indent=2))

        if response.phase == "TOOL" and response.tool_name:
            tool_args = response.tool_args or {}
            observation = run_tool(response.tool_name, tool_args)
            print_step("OBSERVE", observation)
            messages.append(
                {
                    "role": "user",
                    "content": textwrap.dedent(
                        f"""
                        OBSERVE: {observation}

                        Continue the START -> THINK -> TOOL -> OBSERVE -> OUTPUT loop.
                        Keep the response as valid JSON.
                        """
                    ).strip(),
                }
            )
            continue

        if response.phase == "OUTPUT" or response.done:
            quality_issues = _validate_generated_output()
            if quality_issues:
                observation = json.dumps({"ok": False, "quality_issues": quality_issues})
                print_step("OBSERVE", observation)
                messages.append(
                    {
                        "role": "user",
                        "content": textwrap.dedent(
                            f"""
                            OBSERVE: {observation}

                            Do not finish yet. Refine files in output/ and continue the loop.
                            Return valid JSON only.
                            """
                        ).strip(),
                    }
                )
                continue

            final_message = response.message or response.summary or "Task complete."
            print_step("OUTPUT", final_message)
            open_final_browser_page()
            return

        messages.append(
            {
                "role": "user",
                "content": "Proceed to the next loop phase. Keep the response as valid JSON.",
            }
        )

    print_step("OUTPUT", "Maximum agent steps reached before completion.")


def bootstrap_static_assets() -> None:
    create_folder(OUTPUT_DIR)


def main() -> None:
    load_dotenv()
    bootstrap_static_assets()

    default_model = os.getenv("MODEL", "gemma-4-26b-a4b-it")

    parser = argparse.ArgumentParser(description="Terminal AI agent for cloning the Scaler Academy homepage.")
    parser.add_argument("--task", help="Run one task immediately and then return to interactive chat.")
    parser.add_argument("--model", default=default_model, help="LLM model name to use.")
    args = parser.parse_args()

    client = build_client()

    if args.task:
        run_task = DEFAULT_START_TASK if args.task.strip().lower() == "start" else args.task
        run_agent_for_task(client, args.model, run_task)

    print("\nTerminal AI agent ready. Type a task, or 'quit' to exit.")
    while True:
        try:
            task = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if task.lower() in {"quit", "exit", "q"}:
            print("Exiting.")
            break
        if not task:
            continue

        run_task = DEFAULT_START_TASK if task.lower() == "start" else task
        run_agent_for_task(client, args.model, run_task)


if __name__ == "__main__":
    main()
