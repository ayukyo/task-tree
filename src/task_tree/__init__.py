"""task-tree: a local-first project knowledge and task tree."""

__version__ = "0.2.0.dev0"

from .core.service import TaskTree  # noqa: E402
from .errors import ErrorCode, TaskTreeError  # noqa: E402

__all__ = ["ErrorCode", "TaskTree", "TaskTreeError", "__version__"]
