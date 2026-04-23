"""
LEC Intelligence OS — PythonREPLTool
RestrictedPython sandboxed executor for safe financial/mathematical calculations.
"""
from __future__ import annotations

import asyncio
import io
import time
from datetime import datetime

from loguru import logger
from RestrictedPython import compile_restricted, safe_globals

from agent.state import ToolResult
from tools.base import BaseTool

_SAFE_BUILTINS: dict = {
    "abs": abs, "round": round, "min": min, "max": max,
    "sum": sum, "len": len, "range": range, "enumerate": enumerate,
    "int": int, "float": float, "str": str, "bool": bool,
    "list": list, "dict": dict, "tuple": tuple, "set": set,
    "sorted": sorted, "reversed": reversed, "zip": zip, "map": map,
    "filter": filter, "isinstance": isinstance, "type": type,
    "pow": pow, "divmod": divmod,
    "True": True, "False": False, "None": None,
}


class PythonREPLTool(BaseTool):
    name = "python_repl"
    description = (
        "Execute safe Python for mathematical, financial, and statistical calculations. "
        "Supports: arithmetic, compound interest, percentage calculations, statistics. "
        "Blocked: file I/O, network calls, imports of unsafe modules."
    )
    cost_per_call: float = 0.0

    def _execute_sync(self, code: str) -> tuple[str, str]:
        stdout_buf = io.StringIO()

        def _print(*args: object, **kwargs: object) -> None:
            stdout_buf.write(" ".join(str(a) for a in args) + "\n")

        import math, statistics, decimal
        restricted_globals: dict = {
            **safe_globals,
            "__builtins__": _SAFE_BUILTINS,
            "_print_": _print,
            "print": _print,
            "math": math,
            "statistics": statistics,
            "decimal": decimal,
        }
        try:
            byte_code = compile_restricted(code, "<lec_repl>", "exec")
            exec(byte_code, restricted_globals)
            return stdout_buf.getvalue().strip(), ""
        except SyntaxError as e:
            return "", f"SyntaxError: {e}"
        except Exception as e:
            return "", f"RuntimeError: {type(e).__name__}: {e}"

    async def run(self, code: str, step_id: int = 0) -> ToolResult:
        start = time.monotonic()
        try:
            stdout, error = await asyncio.wait_for(
                asyncio.to_thread(self._execute_sync, code),
                timeout=5.0,
            )
            latency = (time.monotonic() - start) * 1000
            if error:
                logger.warning(f"PythonREPL error: {error}")
                return ToolResult(
                    tool_name=self.name, step_id=step_id,
                    status="error", error=error,
                    latency_ms=latency, timestamp=datetime.utcnow(),
                )
            output = stdout or "Code executed successfully (no output)"
            logger.info(f"PythonREPL success ({latency:.0f}ms)")
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="success", output=output,
                latency_ms=latency, timestamp=datetime.utcnow(),
            )
        except asyncio.TimeoutError:
            latency = (time.monotonic() - start) * 1000
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="timeout", error="Execution exceeded 5s timeout",
                latency_ms=latency, timestamp=datetime.utcnow(),
            )
        except Exception as e:
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="error", error=f"{type(e).__name__}: {e}",
                latency_ms=(time.monotonic() - start) * 1000,
                timestamp=datetime.utcnow(),
            )