"""Built-in themes.

Both palettes were checked for lightness band, chroma, contrast and adjacent-pair
separation under simulated colour-vision deficiency, each on its own surface. The
order of the colours is part of that result, so keep it when editing.
"""

THEMES = {
    "light": {
        "scheme": "light",
        "bg": "#f6f8fa", "surface": "#ffffff", "border": "#d8dee4", "grid": "#eaeef2",
        "accent": "#0969da", "on_accent": "#ffffff",
        "text": "#1f2328", "text_dim": "#57606a", "muted": "#6e7781",
        "good": "#1a7f37", "warn": "#bf8700", "bad": "#cf222e",
        "palette": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
        "seq": ["#e4f0fe", "#9dc8f7", "#519ced", "#2370cd", "#0e3d7e"],
        "div": ["#2370cd", "#9dc8f7", "#efefef", "#f5a9a4", "#cf3a3b"],
        "empty": "#ebedf0",
    },
    "dark": {
        "scheme": "dark",
        "bg": "#0d1117", "surface": "#161b22", "border": "#30363d", "grid": "#21262d",
        "accent": "#58a6ff", "on_accent": "#0d1117",
        "text": "#e6edf3", "text_dim": "#a3adb8", "muted": "#8b949e",
        "good": "#3fb950", "warn": "#d29922", "bad": "#f85149",
        "palette": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
        "seq": ["#12294a", "#0f4a96", "#2370cd", "#519ced", "#b6d5f8"],
        "div": ["#519ced", "#1f4f86", "#383838", "#8a3434", "#eb6263"],
        "empty": "#21262d",
    },
}
