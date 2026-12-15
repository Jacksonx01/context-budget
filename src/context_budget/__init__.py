"""context-budget: how much context do your agent instruction files eat?"""

from .core import (
    DuplicateGroup,
    FileReport,
    ScanReport,
    Section,
    collect_files,
    estimate_tokens,
    scan_paths,
    split_sections,
)

__version__ = "0.1.0"

__all__ = [
    "DuplicateGroup",
    "FileReport",
    "ScanReport",
    "Section",
    "__version__",
    "collect_files",
    "estimate_tokens",
    "scan_paths",
    "split_sections",
]
