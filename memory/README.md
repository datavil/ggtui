# Memory index

Critical lessons: approaches that work, or that break things. One file per lesson.
Add a line here for every new file. Format: `- [Title](file.md): one-line hook`.

- [Textual traps in the workspace app](textual_workspace_traps.md): never shadow Textual's private or public names on App/Widget subclasses (`_resize_timer`, `history`, `watch`); `priority=True` for global keys; drop answered entries from "asked" sets.
- [matplotlib figures: pickling snapshots](matplotlib_figures_pickle.md): category axes hold an unpicklable `itertools.count`; close in pyplot before pickling; restyle a fresh copy.
- [plotnine and lets-plot plots](plotnine_lets_plot.md): plotnine themes re-show blank elements; keep the ggplot (deep copy) and re-draw; lets-plot exports PNG natively.
