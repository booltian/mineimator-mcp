"""Mine-imator scenes in Python. See docs/GUIDE.md, or ask the MCP server's `guide` tool."""
from .scene import B, Face, Obj, Project, hop, look
from .faces import FEELINGS, STYLES, PaintedFace  # needs .scene first
from .limbs import HANDS, Hands, Stiff, held, wield
from .moves import GAITS, MOVES, POSES, act, climb, place, run, walk
from .wear import WEAR, Wear

__version__ = "1.34.1"
__all__ = ["B", "FEELINGS", "Face", "GAITS", "HANDS", "Hands", "MOVES", "Obj", "POSES", "PaintedFace", "Project", "STYLES", "Stiff", "WEAR", "Wear", "act", "climb", "held", "hop", "look", "place", "run", "walk", "wield"]
