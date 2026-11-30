# Memory index

Critical lessons: approaches that work, or that break things. One file per lesson.
Add a line here for every new file. Format: `- [Title](file.md): one-line hook`.

- [Textual traps in the workspace app](textual_workspace_traps.md): never shadow Textual's private or public names on App/Widget subclasses (`_resize_timer`, `history`, `watch`); `priority=True` for global keys; drop answered entries from "asked" sets.
