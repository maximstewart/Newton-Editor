# Python imports
import tempfile

from pathlib import Path
from xml.sax.saxutils import quoteattr

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from .dto import Look, Theme



# Note: GtkSource's styles for the editor, and which of our colors they get.
EDITOR_STYLES: dict[str, dict[str, str]] = {
    "text":                { "foreground": "text" },
    "cursor":              { "foreground": "cursor" },
    "selection":           { "background": "selection" },
    "current-line":        { "background": "current_line" },
    "line-numbers":        { "foreground": "line_numbers" },
    "current-line-number": { "foreground": "text" },
    "bracket-match":       { "background": "brackets" }
}
# Note: Same for code. Each language has its own styles, which go by these.
CODE_STYLES: dict[str, str] = {
    "comment":           "comment shebang doc-comment-element",
    "string":            "string",
    "string.special":    "special-string",
    "escape":            "special-char",
    "number":            "number decimal base-n-integer floating-point complex",
    "constant":          "constant",
    "constant.builtin":  "boolean special-constant character",
    "keyword":           "keyword statement preprocessor reserved",
    "operator":          "operator",
    "function":          "function",
    "function.builtin":  "builtin",
    "type":              "type",
    "key":               "identifier",
    "heading":           "heading",
    "link":              "link-destination link-text",
    "raw":               "inline-code preformatted-section",
    "emphasis":          "emphasis",
    "strong":            "strong-emphasis"
}



class StyleSchemes:
    """ Makes GtkSource's style schemes of a theme. They don't have a background. """

    def __init__(self):
        super(StyleSchemes, self).__init__()

        self._looks: dict[str, Look] = {}


    def get_look(self, theme: Theme) -> Look:
        if not theme.theme_id in self._looks:
            self._looks[theme.theme_id] = self._make_look(theme)

        return self._looks[theme.theme_id]

    def _make_look(self, theme: Theme) -> Look:
        scheme_id = f"syntax-theme-{theme.theme_id}"
        editor    = self._get_editor_styles(theme)
        code      = self._get_code_styles(theme)

        # Note: GtkSource only reads them from files, and keeps them once it has.
        with tempfile.TemporaryDirectory() as folder:
            self._write(folder, scheme_id, theme.name, [*editor, *code])
            self._write(folder, f"{scheme_id}-plain", theme.name, editor)

            manager = GtkSource.StyleSchemeManager()
            manager.set_search_path([folder])

            return Look(
                theme, manager.get_scheme(scheme_id), manager.get_scheme(f"{scheme_id}-plain")
            )

    def _write(self, folder: str, scheme_id: str, name: str, styles: list[str]):
        Path(folder, f"{scheme_id}.xml").write_text( "\n".join([
            f"<style-scheme id={quoteattr(scheme_id)} name={quoteattr(name)} version=\"1.0\">",
            *styles,
            "</style-scheme>"
        ]) )

    def _get_editor_styles(self, theme: Theme) -> list[str]:
        return [
            self._to_xml( name, {
                key: self._to_color( theme.editor[color] ) for key, color in colors.items()
            } )
            for name, colors in EDITOR_STYLES.items()
        ]

    def _get_code_styles(self, theme: Theme) -> list[str]:
        styles = []
        for name, targets in CODE_STYLES.items():
            style      = theme.styles[name]
            attributes = { key: "true" for key in ["bold", "italic"] if style.get(key) }
            if "color" in style: attributes["foreground"] = self._to_color( style["color"] )

            styles += [ self._to_xml(f"def:{target}", attributes) for target in targets.split() ]

        return styles

    def _to_xml(self, name: str, attributes: dict[str, str]) -> str:
        text = " ".join( f"{key}={quoteattr(value)}" for key, value in attributes.items() )
        return f"<style name={quoteattr(name)} {text}/>"

    def _to_color(self, color: str) -> str:
        # Note: It takes any color after a '#', and the name of one without it.
        return color if color.startswith("#") else f"#{color}"
