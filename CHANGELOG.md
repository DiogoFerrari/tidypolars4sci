## [0.0.1.23]

* `tp.map()` now always calls the function with one positional argument
  per column, in the order of `cols` (e.g. `tp.map(['a', 'b'], lambda a, b: a + b)`).
  With a single column the function receives the value itself, not a
  one-element list. Functions written as `lambda row: row[0] ...` must
  be updated.
* `tibble.replace()` gains a `strict` argument. By default (`False`),
  variable names in the replacement dictionary that are not in the data
  are ignored; with `strict=True` an error is raised.
* `tp.map()` gains `parallel` and `n_jobs` arguments. With
  `parallel=True` the rows are processed in separate worker processes
  (Linux, macOS, and Windows), by default using all CPU cores but two.
  Off by default; useful only when each call is slow (e.g. fitting a
  model per row). Adds `joblib` as a dependency.
* `tibble.crossing()` accepts dictionaries (keys become variable names),
  with a `flatten_dict` option to flatten nested lists in the values.
* `tibble.crossing()` gains a `format` argument. With `format='long'`
  the variables are stacked in two columns, `key` (variable names) and
  `values`, instead of one column per variable. The column names can be
  set with `long_colnames`; a numeric suffix (`key1`, `values1`, ...) is
  added when the names already exist in the data.
* `tibble.to_latex()` gains a `stamp` argument, a text printed
  diagonally across the table like a watermark, e.g.
  `stamp="Placeholder\n(simulated data)"`. The stamp is centered
  automatically on tables of any size, including scaled, rotated, and
  multipage (`longtable=True`) tables, where each page gets its own
  stamp. The table code stays self-contained (no custom LaTeX command
  or .sty file; it needs only the packages graphicx and xcolor). The
  new `stamp_features` dictionary changes the color, size, angle, and
  other features of the stamp.
* Fixes in `tibble.to_latex()` with `longtable=True`: a table with a
  caption and no label failed to compile; the caption was printed twice
  on the first page when there was a label; without a caption the
  caption was "None"; a row of the body with the same content as the
  header row was replaced by the header; and `position=None` produced
  an incomplete table.

## [0.0.1.22] 

* Minor corrections to create latex tables using tibble.to_latex()

## [0.0.1] 

* First release of `tidypolars4sci`
