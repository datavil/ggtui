# matplotlib figures: pickling snapshots

- A category axis (`ax.bar(["a", "b"], ...)`, every seaborn categorical plot) holds an
  `itertools.count` in matplotlib's `UnitData`, which does not pickle. A plain
  `pickle.dumps(figure)` then fails, and the figure silently falls back to the live
  object. `figures._dumps` uses a pickler with its own `dispatch_table` entry for
  `itertools.count` (never the global `copyreg`).
- Close a figure in pyplot before pickling it: a pyplot-managed figure pickles with
  `_restore_to_pylab`, and unpickling it registers it in pyplot again (it would then be
  sent again at the next block's end).
- Restyle and resize a fresh copy (`KeptFigure.figure()`), never the kept one: drawing
  makes new ticks that copy the first tick's colors, so undoing a restyle leaks.
