"""Mine-imator scenes in Python. See docs/GUIDE.md, or ask the MCP server's `guide` tool."""
from .scene import B, Face, Obj, Project, hop, look
from .faces import FEELINGS, STYLES, PaintedFace  # needs .scene first

__version__ = "1.5.0"
__all__ = ["B", "FEELINGS", "Face", "Obj", "PaintedFace", "Project", "STYLES", "hop", "look"]
