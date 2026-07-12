"""
AiExecutionEngine - Parses and executes AI-generated code/command actions.
Ported from Kotlin com.silica.assistant.core.AiExecutionEngine
"""

import re
import subprocess
import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class CreateFolder:
    path: str


@dataclass
class CreateFile:
    path: str
    code: str


@dataclass
class RunCommand:
    command: str


@dataclass
class ParseResult:
    actions: list
    result_text: str


@dataclass
class CodeBlock:
    language: str
    code: str


class AiExecutionEngine:
    """Parses AI responses into executable file/folder/command actions."""

    PROJECTS_BASE = "SilicaProjects"
    HOME_PATH = str(Path.home())

    @classmethod
    def extract_code_blocks(cls, text: str) -> list[CodeBlock]:
        """Extract code blocks from markdown-style triple backtick fences."""
        blocks: list[CodeBlock] = []
        pattern = r"```(\w*)\s*\n([\s\S]*?)```"
        for match in re.finditer(pattern, text):
            lang = match.group(1) if match.group(1) else "text"
            code = match.group(2).strip()
            if code:
                blocks.append(CodeBlock(lang, code))
        return blocks

    @classmethod
    def parse_actions(cls, response: str) -> ParseResult | None:
        """Parse an AI response into executable actions."""
        full_text = response.strip()
        actions: list = []
        result_text = "Selesai~"

        lines = full_text.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            action_match = re.match(r"ACTION:\s*(\w+)", line, re.IGNORECASE)
            if action_match:
                action_type = action_match.group(1).lower()
                i += 1

                # Find FILE: (optional for run_command)
                file_path = ""
                while i < len(lines):
                    fl = lines[i].strip()
                    file_match = re.match(r"FILE:\s*(.+)", fl, re.IGNORECASE)
                    if file_match:
                        file_path = file_match.group(1).strip()
                        file_path = cls._resolve_path(file_path)
                        i += 1
                    break

                # If next line starts with COMMAND, skip PREV block
                if i < len(lines):
                    cmd_check = lines[i].strip()
                    cmd_match = re.match(r"COMMAND:\s*(.+)", cmd_check, re.IGNORECASE)
                    if cmd_match:
                        actions.append(RunCommand(cmd_match.group(1).strip()))
                        i += 1
                        continue

                # Collect CODE block
                code_block_lines = []
                while i < len(lines):
                    cl = lines[i]
                    if cl.strip().startswith("```"):
                        code_match = re.search(r"```(\w*)\s*\n([\s\S]*?)```",
                                               cl + "\n" + "\n".join(lines[i + 1:]))
                        if code_match:
                            code_block_lines.append(code_match.group(2).strip())
                            content_lines = code_match.group(2).split("\n")
                            i += 1 + len(content_lines) + 1
                            continue
                        i += 1
                        continue
                    cmd_match = re.match(r"COMMAND:\s*(.+)", cl.strip(), re.IGNORECASE)
                    res_match = re.match(r"RESULT:\s*(.+)", cl.strip(), re.IGNORECASE)
                    act_match = re.match(r"ACTION:\s*(\w+)", cl.strip(), re.IGNORECASE)
                    if cmd_match:
                        actions.append(RunCommand(cmd_match.group(1).strip()))
                        i += 1
                        break
                    if res_match:
                        result_text = res_match.group(1).strip()
                        i += 1
                        continue
                    if act_match:
                        break
                    if cl.strip() and not cl.strip().startswith("CODE:"):
                        code_block_lines.append(cl.strip())
                    i += 1

                code = "\n".join(code_block_lines).strip()

                if action_type == "create_folder" and file_path:
                    actions.append(CreateFolder(file_path))
                elif action_type == "create_file":
                    if file_path and code:
                        actions.append(CreateFile(file_path, code))
                    elif code:
                        actions.append(CreateFile(f"{cls.PROJECTS_BASE}/project/file.txt", code))
                elif action_type == "run_command":
                    cmd = file_path if file_path else code
                    if cmd:
                        actions.append(RunCommand(cmd))
                continue
            i += 1

        # Fallback: extract raw code blocks into files
        if not actions:
            blocks = cls.extract_code_blocks(full_text)
            if blocks:
                project_name = "project"
                actions.append(CreateFolder(f"{cls.PROJECTS_BASE}/{project_name}"))
                for idx, block in enumerate(blocks):
                    ext_map = {
                        "python": ".py", "py": ".py",
                        "bash": ".sh", "sh": ".sh",
                        "javascript": ".js", "js": ".js",
                        "typescript": ".ts", "ts": ".ts",
                        "kotlin": ".kt", "java": ".java",
                        "ruby": ".rb", "rb": ".rb",
                        "go": ".go",
                    }
                    ext = ext_map.get(block.language.lower(), ".txt")
                    filename = f"main{ext}" if len(blocks) == 1 else f"file{idx + 1}{ext}"
                    actions.append(CreateFile(f"{cls.PROJECTS_BASE}/{project_name}/{filename}", block.code))

        return ParseResult(actions, result_text) if actions else None

    @classmethod
    def _resolve_path(cls, path: str) -> str:
        """Resolve a relative path to an absolute project path."""
        trimmed = path.strip()
        if trimmed.startswith("/"):
            return trimmed
        if trimmed.startswith("~"):
            return trimmed.replace("~", cls.HOME_PATH, 1)
        if trimmed.startswith(cls.PROJECTS_BASE):
            return trimmed
        return f"{cls.PROJECTS_BASE}/{trimmed}"

    @classmethod
    def execute_actions(cls, actions: list) -> str:
        """Execute a list of actions and return output."""
        outputs: list[str] = []
        try:
            for action in actions:
                if isinstance(action, CreateFolder):
                    path = Path(cls._resolve_path(action.path))
                    path.mkdir(parents=True, exist_ok=True)
                    outputs.append(f"[DIR] {action.path}")
                elif isinstance(action, CreateFile):
                    path = Path(cls._resolve_path(action.path))
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(action.code)
                    outputs.append(f"[FILE] {action.path}")
                elif isinstance(action, RunCommand):
                    result = subprocess.run(
                        action.command, shell=True, capture_output=True, text=True, timeout=30
                    )
                    outputs.append(f"$ {action.command}")
                    if result.stdout.strip():
                        outputs.extend(f"  {line}" for line in result.stdout.strip().split("\n")[:20])
                    if result.stderr.strip():
                        outputs.extend(f"  ! {line}" for line in result.stderr.strip().split("\n")[:5])
                else:
                    logger.warning(f"Unknown action type: {type(action)}")
            return "\n".join(outputs)
        except Exception as e:
            logger.error(f"Error executing actions: {e}")
            return f"Error: {e}"
