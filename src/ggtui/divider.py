"""The one-column divider between the console and the tabs, which the mouse drags.

``PaneDivider`` only reports where the mouse is while it is held (``Dragged``); the
app turns that into the console's share of the width, bounds it and keeps it. The
divider is blank until the mouse is over it or holds it, then a bar in the focus
color. It does not know about keys (Alt+Shift+Left/Right live in the app).
"""

from __future__ import annotations

from textual import events
from textual.app import RenderResult
from textual.message import Message
from textual.widget import Widget


class PaneDivider(Widget):
    """A blank column between two panes that the mouse drags left and right."""

    DEFAULT_CSS = """
    PaneDivider { width: 1; height: 1fr; background: ansi_default; }
    PaneDivider:hover, PaneDivider.held { border-left: outer $ggtui-frame-focus; }
    """

    class Dragged(Message):
        """The mouse holds the divider at a screen column.

        Parameters
        ----------
        screen_x : int
            The mouse's screen column.
        released : bool
            True for the last message of a drag, sent when the button goes up.
        """

        def __init__(self, screen_x: int, released: bool) -> None:
            super().__init__()
            self.screen_x = screen_x
            self.released = released

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self.held = False
        self.moved = False  # the mouse left the divider's column while held

    def render(self) -> RenderResult:
        """Draw nothing: the bar is the hover border."""
        return ""

    def on_mouse_down(self, event: events.MouseDown) -> None:
        """Take the mouse until the button goes up."""
        event.stop()
        self.held = True
        self.moved = False
        self.add_class("held")
        self.capture_mouse()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        """Report the mouse's column while the divider is held."""
        if self.held and (self.moved or event.screen_x != self.region.x):
            event.stop()
            self.moved = True
            self.post_message(self.Dragged(event.screen_x, released=False))

    def on_mouse_up(self, event: events.MouseUp) -> None:
        """Let the mouse go and report where the drag ended (a click reports nothing)."""
        if self.held:
            event.stop()
            self.held = False
            self.remove_class("held")
            self.release_mouse()
            if self.moved:
                self.post_message(self.Dragged(event.screen_x, released=True))
