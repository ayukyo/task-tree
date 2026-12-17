"""Domain kernel; intentionally independent from MCP and host runtimes."""

from .service import TaskTree

__all__ = ["TaskTree"]
