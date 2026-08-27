from dataclasses import dataclass
from pathlib import Path


@dataclass
class OutputFile:
    path: Path
    filename: str
    content_type: str
