# plotnine and lets-plot plots

- Adding a plotnine `theme(panel_grid_major=element_line(...))` to a theme that blanks
  that element (`theme_classic`'s grid) shows it again. `plotnine_pane_theme` sets an
  element only when `own.T.is_blank(name)` is False (that lookup follows inheritance).
- Keep the plotnine `ggplot`, not a drawn figure: re-drawing with
  `theme(figure_size=..., dpi=...)` lays it out for the pane's size. `p.draw()` is not
  registered in pyplot (it is not re-sent at the block's end), but close it anyway.
  Keep a pickle round trip, not `copy.deepcopy`: plotnine's `__deepcopy__` shares
  `data`, so a later `frame["y"] = ...` would change the kept plot (and `p += x`
  mutates `p`). plotnine 0.15 has no `element_geom`: black default geoms get the
  pane's ink through the drawn copy's `layer.geom.DEFAULT_AES`, never the class's.
- lets-plot (4.11) writes PNGs itself (`to_png(w=, h=, unit="px", scale=)`), no browser
  or cairosvg; its native code prints a Fontconfig warning to the process's stderr
  (the worker's temp file). Its `PlotSpec` is only ever a whole plot (layers are
  `LayerSpec`, themes `FeatureSpec`); outside a notebook `p.show()` prints the spec.
- plotnine takes pandas only (no dict, and polars needs pyarrow): examples build
  `pd.DataFrame(frame.to_dict(as_series=False))`.
