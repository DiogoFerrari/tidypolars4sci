import inspect
import polars as pl
from .utils import (
    _AUTO_DTYPE_ATTR,
    _ROW_NUMBER_COLUMN,
    _as_list,
    _col_expr,
    _col_exprs,
    _is_constant,
    _is_expr,
    _is_list,
    _is_iterable,
    _is_series,
    _is_string,
    _str_to_lit
    )

__all__ = [
    "between", "case_when", "coalesce", "func", "if_else", "is_finite",
    "is_in", "is_infinite", "is_not", "is_not_in", "is_not_null", "is_null",
    "lead", "map", "n_distinct", "rep", "replace_null", "round", "row_number",
]

def between(x, left, right):
    """
    Test if values of a column are between two values

    Parameters
    ----------
    x : Expr, Series
        Column to operate on
    left : int
        Value to test if column is greater than or equal to
    right : int
        Value to test if column is less than or equal to

    Examples
    --------
    >>> df = tp.tibble(x = range(4))
    >>> df.filter(tp.between(col('x'), 1, 3))
    """
    x = _col_expr(x)
    return x.is_between(left, right)

def coalesce(*args):
    """
    Coalesce missing values

    Parameters
    ----------
    args : Expr
        Columns to coalesce

    Examples
    --------
    >>> df.mutate(abs_x = tp.cast(col('x'), tp.Float64))
    """
    return pl.coalesce(*args)

def if_else(condition, true, false):
    """
    If Else

    Parameters
    ----------
    condition : Expr
        A logical expression
    true :
        Value if the condition is true
    false :
        Value if the condition is false

    Examples
    --------
    >>> df = tp.tibble(x = range(1, 4))
    >>> df.mutate(if_x = tp.if_else(col('x') < 2, 1, 2))
    """
    return pl.when(condition).then(true).otherwise(false)

def lead(x, n: int = 1, default = None):
    """
    Get leading values

    Parameters
    ----------
    x : Expr, Series
        Column to operate on

    n : int
        Number of positions to lead by

    default : optional
        Value to fill in missing values

    Examples
    --------
    >>> df.mutate(lead_x = tp.lead(col('x')))
    >>> df.mutate(lead_x = col('x').lead())
    """
    x = _col_expr(x)
    return x.shift(-n, fill_value = default)

def is_finite(x):
    return _col_expr(x).is_finite()

def is_in(x, values):
    return _col_expr(x).is_in(values)

def is_infinite(x):
    return _col_expr(x).is_infinite()

def is_not(x):
    return ~_col_expr(x)

def is_not_in(x, values):
    return ~is_in(x, values)

def is_not_null(x):
    return _col_expr(x).is_not_null()

def is_null(x):
    return _col_expr(x).is_null()

def n_distinct(x):
    """
    Get number of distinct values in a column

    Parameters
    ----------
    x : Expr, Series
        Column to operate on

    Examples
    --------
    >>> df.summarize(min_x = tp.n_distinct('x'))
    >>> df.summarize(min_x = tp.n_distinct(col('x')))
    """
    x = _col_expr(x)
    return x.n_unique()

def rep(x, times = 1):
    """
    Replicate the values in x

    Parameters
    ----------
    x : const, Series
        Value or Series to repeat
    times : int
        Number of times to repeat

    Examples
    --------
    >>> tp.rep(1, 3)
    >>> tp.rep(pl.Series(range(3)), 3)
    """
    from .tibble_df import tibble

    if isinstance(x, tibble):
        if times <= 0:
            return x.head(0)
        return x.bind_rows(*([x] * (times - 1)))
    if _is_constant(x):
        out = [x]
    elif _is_series(x):
        out = x.to_list()
    elif _is_list(x):
        out = x
    elif _is_iterable(x):
        out = list(x)
    else:
        raise ValueError("Incompatible type")
    if _is_list(out):
        out = pl.Series(out * times)
    return out

def replace_null(x, replace = None):
    """
    Replace null values

    Parameters
    ----------
    x : Expr, Series
        Column to operate on

    Examples
    --------
    >>> df = tp.tibble(x = [0, None], y = [None, None])
    >>> df.mutate(x = tp.replace_null(col('x'), 1))
    """
    x = _col_expr(x)
    if replace is None:
        return x
    return x.fill_null(replace)

def round(x, digits = 0):
    """
    Get column standard deviation

    Parameters
    ----------
    x : Expr, Series
        Column to operate on
    digits : int
        Decimals to round to

    Examples
    --------
    >>> df.mutate(x = tp.round(col('x')))
    """
    x = _col_expr(x)
    return x.round(digits)

def row_number():
    """
    Return a one-based row number inside mutate().

    With ``by=`` or ``group_by()``, return a unique ID for each group,
    numbered in first-appearance order. All rows in a group share its ID.
    This grouped behavior differs from tidyverse's row_number(), which
    numbers rows within groups; it corresponds to group IDs instead.

    Examples
    --------
    >>> df.mutate(row_num = tp.row_number())
    >>> df.mutate(group_id = tp.row_number(), by = 'group')
    """
    return pl.col(_ROW_NUMBER_COLUMN).alias('row_number')

def case_when(*args, _default = None):
    """
    Case when

    Parameters
    ----------
    expr : Expr
        A logical expression

    Examples
    --------
    >>> df = tp.tibble(x = range(1, 4))
    >>> df.mutate(
    >>>    case_x = tp.case_when(tp.col('x') < 2, 1,
    >>>                          tp.col('x') < 3, 2,
    >>>                          _default = 0)
    >>> )
    """
    if len(args) == 1 and _default is None:
        return pl.when(args[0])
    if not args or len(args) % 2:
        raise ValueError("case_when requires condition/value pairs or a single condition for .then()")
    conditions = [args[i] for i in range(0, len(args), 2)]
    values = [args[i] for i in range(1, len(args), 2)]
    values = [_str_to_lit(value) for value in values]
    for i in range(len(conditions)):
        if i == 0:
            expr = pl.when(conditions[i]).then(values[i])
        else:
            expr = expr.when(conditions[i]).then(values[i])
    _default = _str_to_lit(_default)
    expr = expr.otherwise(_default)
    return expr

def map(cols, _fun, return_dtype=None, parallel=False, n_jobs=None):
    """
    Apply function by row

    Parameters
    ----------
    cols : list of str
        A list with the name of the columns in the data to apply function

    _fun : a function
        The function to apply to the columns. It is called once per row
        and always receives one positional argument per column, in the
        order of ``cols``. With ``cols=['data', 'cyl']`` use
        ``lambda data, cyl: ...``; with a single column, ``cols=['x']``,
        use ``lambda x: ...`` (the function receives the value itself,
        not a list). A function accepting ``*args`` also works.

    return_dtype : Polars data type, optional
        Data type returned by the function. If None (default), the type
        is resolved from the results inside mutate(): strings, numbers,
        booleans, dates, etc. get the matching Polars type, and Python
        objects such as fitted models or nested tibbles are kept as
        pl.Object. The function is never called with dummy data.
        Specify a type (e.g. pl.Int64, pl.String, or pl.Object) to skip
        the resolution, or when tp.map is part of a larger expression
        (e.g. tp.map(...) + 1) or used outside mutate().

    parallel : bool, default False
        If True, rows are processed in parallel in separate worker
        processes (joblib's loky backend; works on Linux, macOS, and
        Windows). Only worth it when each call is slow (roughly 50 ms
        or more per row), e.g. fitting a model per row: for fast
        functions the overhead makes it slower than the default. The
        first parallel call in a session also pays a few seconds to
        start the workers, which are then reused by later calls.
        The function must not rely on side effects (changes to global
        variables, printing, etc. do not reach the main session), and
        its inputs and results must be picklable.

    n_jobs : int, optional
        Number of worker processes when ``parallel=True``. If None
        (default), all CPU cores but two are used (at least one), so the
        computer stays responsive. With ``n_jobs=1`` the rows are
        processed in the main session, without worker processes.

    """
    # A single expression (e.g. from str_wrap) cannot go through _as_list
    cols = [cols] if _is_expr(cols) else _as_list(cols)
    # With named columns the callback arity is known before Polars runs it.
    # Selectors can expand to several columns only when a frame is available.
    if all(isinstance(c, str) and not pl.col(c).meta.has_multiple_outputs() for c in cols):
        try:
            signature = inspect.signature(_fun)
        except (TypeError, ValueError):
            pass  # Some extension callables have no inspectable signature.
        else:
            signature.bind(*([None] * len(cols)))
    auto = return_dtype is None
    dtype = pl.Object if auto else return_dtype
    n_jobs = _map_n_jobs(n_jobs) if parallel else 1

    def apply(columns):
        rows = list(zip(*columns))
        if n_jobs > 1 and len(rows) > 1:
            from joblib import Parallel, delayed
            values = Parallel(n_jobs=n_jobs, backend='loky')(
                delayed(_fun)(*row) for row in rows
            )
        else:
            values = [_fun(*row) for row in rows]
        return pl.Series(values, dtype=dtype)

    # Keep Object columns separate: Polars cannot nest them in a struct.
    # _fun always receives one positional argument per column, in the
    # order of cols.
    res = pl.map_batches(
        cols,
        apply,
        return_dtype=dtype,
        **_MAP_BATCHES_KWARGS,
    )
    if auto:
        setattr(res, _AUTO_DTYPE_ATTR, True)
    return res

def _map_n_jobs(n_jobs):
    # Default: all cores but two, so parallel map does not lock the machine
    if n_jobs is None:
        from joblib import cpu_count
        return max(1, cpu_count() - 2)
    if isinstance(n_jobs, bool) or not isinstance(n_jobs, int) or n_jobs < 1:
        raise ValueError("n_jobs must be a positive integer or None")
    return n_jobs

# is_elementwise is not available in pl.map_batches for older Polars
_MAP_BATCHES_KWARGS = (
    {'is_elementwise': True}
    if 'is_elementwise' in inspect.signature(pl.map_batches).parameters
    else {}
)

def func(fn):
    """
    Wrap a function for use with tp.map()

    tp.map() already calls the function with one positional argument
    per column, so ``tp.func(fn)`` behaves like ``fn`` itself. It is
    kept for backward compatibility.

    Examples
    --------
    >>> def add(a, b): return a + b
    >>> df.mutate(s = tp.map(['a', 'b'], tp.func(add)))
    """
    return lambda *args: fn(*args)
    

