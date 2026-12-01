import polars as pl
import functools as ft
from .utils import (_as_list,
                    _col_expr,
                    _col_exprs,
                    _kwargs_as_exprs,
                    _mutate_cols,
                    _mutate_groups,
                    _uses_by,
                    _auto_dtype_names,
                    _resolve_auto_dtypes,
                    _filter_kwargs_for,
                    _csv_sep_for,
                    _expand_to_full_path_or_url
                    )
from .funs import map
from .stringr import str_c, str_replace_all
from .stats import *
from .reexports import *
from .type_conversion import *
from .helpers import everything, matches, DescCol, desc, across, where
from operator import not_
import numpy as np
import pandas as pd
import polars.selectors as cs
import re, copy, os, inspect, hashlib
from itertools import chain
import warnings
from scipy.stats import norm as qnorm

# LaTeX replacements for special characters (same as pandas escape=True)
_LATEX_ESCAPES = {
    '\\': '\\textbackslash{}',
    '&': '\\&',
    '%': '\\%',
    '$': '\\$',
    '#': '\\#',
    '_': '\\_',
    '{': '\\{',
    '}': '\\}',
    '~': '\\textasciitilde{}',
    '^': '\\textasciicircum{}',
}

def _latex_escape(s, chars):
    # escape only the characters in 'chars', in a single pass
    if s is None or not chars:
        return s
    pattern = '[' + ''.join(re.escape(c) for c in chars) + ']'
    return re.sub(pattern, lambda m: _LATEX_ESCAPES[m.group(0)], s)

# defaults of the stamp (watermark) of LaTeX tables; see tibble.to_latex()
_LATEX_STAMP_FEATURES = {
    'color': 'red!25!white',
    'size': 'Huge',
    'angle': 45,
    'bold': True,
    'align': 'c',
    'fit': True,
    'layer': 'back',
}
_LATEX_FONT_SIZES = ('tiny', 'scriptsize', 'footnotesize', 'small',
                     'normalsize', 'large', 'Large', 'LARGE', 'huge', 'Huge')

# LaTeX code that places the stamp of a multipage table (longtable).
# A longtable cannot be boxed and measured, so every row saves its
# position on the page to the .aux file and, in the next LaTeX run,
# one row per page draws the stamp centered between the rules of that
# page. Positions are only compared with each other, so this also
# works on rotated (landscape) pages.
# The code of the stamps has no comment character (%), and every line
# ends in a control word, so no "%" is needed to hide the ends of the
# lines. It then survives users that escape all "%" of a table after
# it was created.
_LATEX_STAMP_LONGTABLE = r"""\ifdefined\pdfsavepos
\global\let\tpstampS\pdfsavepos \global\let\tpstampX\pdflastxpos \global\let\tpstampY\pdflastypos
\else
\global\let\tpstampS\savepos \global\let\tpstampX\lastxpos \global\let\tpstampY\lastypos
\fi
\protected\def\tpstamprec#1{\tpstampS\expandafter\write\csname @auxout\endcsname{\string\expandafter\string\gdef\string\csname\space <ID>@p@#1\string\endcsname{\the\value{page}}\string\expandafter\string\gdef\string\csname\space <ID>@x@#1\string\endcsname{\the\tpstampX sp}\string\expandafter\string\gdef\string\csname\space <ID>@y@#1\string\endcsname{\the\tpstampY sp}}}\relax
\protected\def\tpstampanchor#1{\tpstamprec{#1}\ifcsname <ID>@p@#1\endcsname
\edef\tpstampp{\csname <ID>@p@#1\endcsname}\relax
\edef\tpstampq{\ifcsname <ID>@p@\the\numexpr#1<NEIGHBOR>\relax\endcsname\csname <ID>@p@\the\numexpr#1<NEIGHBOR>\relax\endcsname\fi}\relax
\ifx\tpstampp\tpstampq\else
\ifcsname <ID>@y@T@\tpstampp\endcsname\ifcsname <ID>@y@B@\tpstampp\endcsname\ifcsname <ID>@x@R\endcsname
\dimen4=\dimexpr\csname <ID>@x@R\endcsname-\csname <ID>@x@L\endcsname\relax
\dimen6=\dimexpr\csname <ID>@y@T@\tpstampp\endcsname-\csname <ID>@y@B@\tpstampp\endcsname\relax
\ifdim\dimen4>0pt \ifdim\dimen6>0pt
\sbox6{<STAMP>}\relax
<FIT>\dimen4=\dimexpr(\csname <ID>@x@L\endcsname+\csname <ID>@x@R\endcsname)/2-\csname <ID>@x@#1\endcsname-\wd6/2\relax
\dimen6=\dimexpr(\csname <ID>@y@T@\tpstampp\endcsname+\csname <ID>@y@B@\tpstampp\endcsname)/2-\csname <ID>@y@#1\endcsname-(\ht6-\dp6)/2\relax
\nointerlineskip\hbox to 0pt{\kern\dimen4 \raisebox{\dimen6}[0pt][0pt]{\box6}\hss}\fi\fi
\fi\fi\fi
\fi
\fi}\relax
"""
warnings.filterwarnings("ignore", category=pl.exceptions.MapWithoutReturnDtypeWarning)

__all__ = [
    "tibble", "TibbleGroupBy",
    "from_pandas", "from_polars",
    "__get_accepted_output_formats__"
    ]

class tibble(pl.DataFrame):
    """
    A data frame object that provides methods familiar to R tidyverse users.
    """
    def __init__(self,  *args, **kwargs):
        if kwargs and not args:
            args = (kwargs,)
            kwargs = {}
        super().__init__(*args, **kwargs)

    @property
    def _constructor(self):
        # '''
        # This method ensures that the method tibble return an instance
        # of tibble, instead of a DataFrame
        # '''
        return self.__class__

    def _repr_html_(self):
        # """
        # Printing method for jupyter

        # Output rows and columns can be modified by setting the following ENVIRONMENT variables:

        # * POLARS_FMT_MAX_COLS: set the number of columns

        # * POLARS_FMT_MAX_ROWS: set the number of rows
        # """
        df = self._display_frame()
        return df._repr_html_()

    def __str__(self):
        return self._display_frame().__str__()

    def __repr__(self):
        return self._display_frame().__repr__()

    def _display_frame(self):
        # polars DataFrame used for printing: nested tables in object
        # columns are shown as a compact [rows x cols] summary
        df = self.to_polars()
        is_table = lambda v: isinstance(v, (pl.DataFrame, pd.DataFrame))
        for col, dtype in df.schema.items():
            if dtype == pl.Object:
                values = df[col].to_list()
                if any(is_table(v) for v in values):
                    values = [_NestedSummary(v) if is_table(v) else v
                              for v in values]
                    df = df.with_columns(pl.Series(col, values, dtype=pl.Object))
        return df

    def __copy__(self):
        # Shallow copy
        # See: https://stackoverflow.com/a/51043609/13254470
        obj = type(self).__new__(self.__class__)
        obj.__dict__.update(self.__dict__)
        return obj

    def __getattribute__(self, attr):
        if attr in _polars_methods:
            raise AttributeError
        return pl.DataFrame.__getattribute__(self, attr)

    def __dir__(self):
        _tidypolars_methods = [
            'arrange', 'bind_cols', 'bind_rows', 'colnames', 'clone', 'count',
            'crossing',
            'distinct', 'drop', 'drop_null', 'head', 'fill', 'filter',
            'group_by', 
            'inner_join', 'left_join', 'mutate', 'names', 'nest',
            'nrow', 'ncol',
            'full_join', 'pivot_longer', 'pivot_wider', 'print',
            'pull', 'relocate', 'rename',
            'replace',
            'replace_null', 'select',
            'separate', 'set_names',
            'slice', 'slice_head', 'slice_tail', 'summarize', 'tail',
            'save_data',
            'to_pandas', 'to_polars', 'unnest'
        ]
        return _tidypolars_methods
    
    def arrange(self, *args):
        """
        Arrange/sort rows

        Parameters
        ----------
        *args : str
            Columns to sort by

        Examples
        --------
        >>> df = tp.tibble({'x': ['a', 'a', 'b'], 'y': range(3)})
        >>> # Arrange in ascending order
        >>> df.arrange('x', 'y')
        >>> # Arrange some columns descending
        >>> df.arrange(tp.desc('x'), 'y')

        Returns
        ------- 
        tibble
            Original tibble orderd by *args
        """
        exprs = _as_list(args)
        desc = [True if isinstance(expr, DescCol) else False for expr in exprs]
        return super()\
            .sort(exprs, descending = desc, nulls_last=True)\
            .pipe(from_polars)

    def bind_cols(self, *args):
        """
        Bind data frames by columns

        Parameters
        ----------
        *args : tibble
            Data frame to bind

        Returns
        ------- 
        tibble
            The original tibble with added columns 
            from the other tibble specified in *args

        Examples
        --------
        >>> df1 = tp.tibble({'x': ['a', 'a', 'b'], 'y': range(3)})
        >>> df2 = tp.tibble({'a': ['c', 'c', 'c'], 'b': range(4, 7)})
        >>> df1.bind_cols(df2)
        """
        frames = _as_list(args)
        out = self.to_polars()
        for frame in frames:
            out = out.hstack(frame)
        return out.pipe(from_polars)
    
    def bind_rows(self, *args):
        """
        Bind data frames by row

        Parameters
        ----------
        *args : tibble, list
            Data frames to bind by row

        Returns
        ------- 
        tibble
            The original tibble with added rows 
            from the other tibble specified in *args

        Examples
        --------
        >>> df1 = tp.tibble({'x': ['a', 'a', 'b'], 'y': range(3)})
        >>> df2 = tp.tibble({'x': ['c', 'c', 'c'], 'y': range(4, 7)})
        >>> df1.bind_rows(df2)
        """
        frames = _as_list(args)
        out = pl.concat([self, *frames], how = "diagonal")
        return out.pipe(from_polars)

    def clone(self):
        """
        Very cheap deep clone
        """
        return super().clone().pipe(from_polars)

    def count(self, *args, sort = False, name = 'n'):
        """
        Returns row counts of the dataset. 
        If bare column names are provided, count() returns counts by group.

        Parameters
        ----------
        *args : str, Expr
            Columns to group by
        sort : bool
            Should columns be ordered in descending order by count
        name : str
            The name of the new column in the output. If omitted, it will default to "n".

        Returns
        ------- 
        tibble
            If no agument is provided, just return the nomber of rows.
            If column names are provided, it will count the unique 
            values across columns

        Examples
        --------
        >>> df = tp.tibble({'a': [1, 1, 2, 3],
        ...:                 'b': ['a', 'a', 'b', 'b']})
        >>> df.count()
        shape: (1, 1)
        ┌─────┐
        │   n │
        │ u32 │
        ╞═════╡
        │   4 │
        └─────┘
        >>> df.count('a', 'b')
        shape: (3, 3)
        ┌─────────────────┐
        │   a   b       n │
        │ i64   str   u32 │
        ╞═════════════════╡
        │   1   a       2 │
        │   2   b       1 │
        │   3   b       1 │
        └─────────────────┘
        """
        args = _as_list(args)
        
        out = self.summarize(pl.len().alias(name), by = args)

        if sort == True:
            out = out.arrange(desc(name))

        return out

    def distinct(self, *args, keep_all = True):
        """
        Select distinct/unique rows

        Parameters
        ----------
        *args : str, Expr
            Columns to find distinct/unique rows

        keep_all : boll
            If True, keep all columns. Otherwise, return
            only the ones used to select the distinct rows.

        Returns
        ------- 
        tibble
            Tibble after removing the repeated rows based on *args

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': ['a', 'a', 'b']})
        >>> df.distinct()
        >>> df.distinct('b')
        """
        args = _as_list(args)
        # 
        if len(args) == 0:
            df = super().unique()
        else:
            df = super().unique(args)
        if not keep_all and len(args) > 0:
            df = df.select(args)
        return df.pipe(from_polars)

    def drop(self, *args):
        """
        Drop unwanted columns

        Parameters
        ----------
        *args : str
            Columns to drop

        Returns
        ------- 
        tibble
            Tibble with columns in *args dropped

        Examples
        --------
        >>> df.drop('x', 'y')
        """
        args = _as_list(args)
        drop_cols = self.select(args).names
        return super().drop(drop_cols).pipe(from_polars)

    def drop_null(self, *args):
        """
        Drop rows containing missing values.

        Parameters
        ----------
        *args : str
            Columns to drop nulls from (defaults to all)

        Returns
        ------- 
        tibble
            Tibble with rows in *args with missing values dropped

        Examples
        --------
        >>> df = tp.tibble(x = [1, None, 3], y = [None, 'b', 'c'], z = range(3)}
        >>> df.drop_null()
        >>> df.drop_null('x', 'y')
        """
        args = _as_list(args)
        if len(args) == 0:
            out = super().drop_nulls()
        else:
            out = super().drop_nulls(args)
        return out.pipe(from_polars)
    
    def equals(self, other, null_equal = True):
        """
        Check if two tibbles are equal
        """
        df = self.to_polars()
        other = other.to_polars()
        return df.equals(other, null_equal = null_equal)
    
    def head(self, n = 5, *, by = None):
        """
        Alias for `.slice_head()`
        """
        return self.slice_head(n, by = by)

    def fill(self, *args, direction = 'down', by = None,
             include_empty_str = False):
        """
        Fill in missing values with previous or next value.
        See also replace_null().

        Parameters
        ----------
        *args : str, dict
            Columns to fill. A dictionary maps column names to values that
            should be treated as null before filling, for example
            ``fill({"status": "missing"})``.
        direction : str
            Direction to fill. One of ['down', 'up', 'downup', 'updown']
        by : str, list
            Columns to group by
        include_empty_str : bool, default=False
            If True, treat empty and whitespace-only strings as null before
            filling. This only affects the selected string columns.

        Returns
        ------- 
        tibble
            Tibble with missing values filled

        Examples
        --------
        >>> df = tp.tibble({'a': [1, None, 3, 4, 5],
        ...                 'b': [None, 2, None, None, 5],
        ...                 'groups': ['a', 'a', 'a', 'b', 'b']})
        >>> df.fill('a', 'b')
        >>> df.fill({'a': -99})
        >>> df.fill('a', 'b', by = 'groups')
        >>> df.fill('a', 'b', direction = 'downup')
        """
        args = _as_list(args)
        values_to_null = {}
        column_args = []
        for arg in args:
            if isinstance(arg, dict):
                values_to_null.update(arg)
            else:
                column_args.append(arg)

        if values_to_null:
            invalid_keys = [
                name for name in values_to_null
                if not isinstance(name, str) or name not in self.names
            ]
            if invalid_keys:
                raise ValueError(
                    "Dictionary keys must be existing column names: "
                    f"{invalid_keys}"
                )
            column_args.extend(values_to_null)

        if len(column_args) == 0:
            return self
        if not isinstance(include_empty_str, bool):
            raise TypeError("include_empty_str must be a boolean")

        args = _col_exprs(column_args)
        data = self
        value_as_null = [
            pl.when(pl.col(name).eq(value))
            .then(None)
            .otherwise(pl.col(name))
            .alias(name)
            for name, value in values_to_null.items()
        ]
        if value_as_null:
            data = self.mutate(*value_as_null)

        if include_empty_str:
            source_schema = self.to_polars().schema
            selected_schema = data.to_polars().select(args).schema
            string_columns = [
                name for name, dtype in selected_schema.items()
                if name in source_schema and dtype == pl.String
            ]
            empty_string_as_null = [
                pl.when(pl.col(name).str.strip_chars().eq(""))
                .then(None)
                .otherwise(pl.col(name))
                .alias(name)
                for name in string_columns
            ]
            if empty_string_as_null:
                data = data.mutate(*empty_string_as_null)

        if direction == 'down':
            # A downward fill propagates each non-null value to the rows
            # beneath it, so a null takes the value from the row above.
            exprs = [arg.forward_fill() for arg in args]
        elif direction == 'up':
            exprs = [arg.backward_fill() for arg in args]
        elif direction == 'downup':
            exprs = [
                arg.fill_null(strategy = 'forward')
                .fill_null(strategy = 'backward')
                for arg in args
            ]
        elif direction == 'updown':
            exprs = [
                arg.fill_null(strategy = 'backward')
                .fill_null(strategy = 'forward')
                for arg in args
            ]
        else:
            raise ValueError("direction must be one of down, up, downup, or updown")

        return data.mutate(*exprs, by = by)

    def filter(self, *args,
               by = None):
        """
        Filter rows on one or more conditions. See also slice().

        Parameters
        ----------
        *args : Expr
            Conditions to filter by
        by : str, list
            Columns to group by

        Returns
        ------- 
        tibble
            A tibble with rows that match condition.

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': ['a', 'a', 'b']})
        >>> df.filter(col('a') < 2, col('b') == 'a')
        >>> df.filter((col('a') < 2) & (col('b') == 'a'))
        >>> df.filter(col('a') <= tp.mean(col('a')), by = 'b')
        """
        args = _as_list(args)
        exprs = ft.reduce(lambda a, b: a & b, args)

        if _uses_by(by):
            out = super().group_by(by).map_groups(lambda x: x.filter(exprs))
        else:
            out = super().filter(exprs)
        
        return out.pipe(from_polars)

    def inner_join(self, df, left_on = None, right_on = None, on = None, suffix = '_right'):
        """
        Perform an inner join

        Parameters
        ----------
        df : tibble
            Lazy DataFrame to join with.
        left_on : str, list
            Join column(s) of the left DataFrame.
        right_on : str, list
            Join column(s) of the right DataFrame.
        on: str, list
            Join column(s) of both DataFrames. If set, `left_on` and `right_on` should be None.
        suffix : str
            Suffix to append to columns with a duplicate name.

        Returns
        ------- 
        tibble
            A tibble with intersection of cases in the original and
            df tibbles.

        Examples
        --------
        >>> df1.inner_join(df2)
        >>> df1.inner_join(df2, on = 'x')
        >>> df1.inner_join(df2, left_on = 'left_x', right_on = 'x')
        """
        if (left_on == None) & (right_on == None) & (on == None):
            on = list(set(self.names) & set(df.names))
        return super().join(df, on, 'inner',
                            left_on = left_on,
                            right_on= right_on,
                            suffix= suffix).pipe(from_polars)

    def left_join(self, df, left_on = None, right_on = None, on = None, suffix = '_right'):
        """
        Perform a left join

        Parameters
        ----------
        df : tibble
            Lazy DataFrame to join with.
        left_on : str, list
            Join column(s) of the left DataFrame.
        right_on : str, list
            Join column(s) of the right DataFrame.
        on: str, list
            Join column(s) of both DataFrames. If set, `left_on` and `right_on` should be None.
        suffix : str
            Suffix to append to columns with a duplicate name.

        Returns
        ------- 
        tibble
             The original tibble with added columns from tibble df if
             they match columns in the original one. Columns to match
             on are given in the function parameters.

        Examples
        --------
        >>> df1.left_join(df2)
        >>> df1.left_join(df2, on = 'x')
        >>> df1.left_join(df2, left_on = 'left_x', right_on = 'x')
        """
        if (left_on == None) & (right_on == None) & (on == None):
            on = list(set(self.names) & set(df.names))
        return super().join(df, on, 'left',  left_on = left_on, right_on= right_on, suffix= suffix).pipe(from_polars)

    def mutate(self, *args, by = None, **kwargs):
        """
        Add or modify columns

        Parameters
        ----------
        *args : Expr
            Column expressions to add or modify
        by : str, list
            Columns to group by
        **kwargs : Expr
            Column expressions to add or modify

        Returns
        ------- 
        tibble
            Original tibble with new column created.
        
        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), c = ['a', 'a', 'b']})
        >>> df.mutate(double_a = col('a') * 2,
        ...           a_plus_b = col('a') + col('b'))
        >>> df.mutate(row_num = row_number(), by = 'c')
        """
        exprs = _as_list(args) + _kwargs_as_exprs(kwargs)

        out = self.to_polars()

        if _uses_by(by):
            out = _mutate_groups(out, exprs, by)
        else:
            out = _mutate_cols(out, exprs)

        out = _resolve_auto_dtypes(out, _auto_dtype_names(_as_list(args), kwargs))

        return out.pipe(from_polars)

    @property
    def names(self):
        """
        Get column names

        Returns
        ------- 
        list
            Names of the columns
        
        Examples
        --------
        >>> df.names
        """
        return super().columns

    @property
    def ncol(self):
        """
        Get number of columns

        Returns
        ------- 
        int
            Number of columns
        
        Examples
        --------
        >>> df.ncol
        """
        return super().shape[1]

    @property
    def nrow(self):
        """
        Get number of rows
        
        Returns
        ------- 
        int
            Number of rows

        Examples
        --------
        >>> df.nrow
        """
        return super().shape[0]

    def full_join(self, df, left_on = None, right_on = None, on = None, suffix: str = '_right'):
        """
        Perform an full join

        Parameters
        ----------
        df : tibble
            Lazy DataFrame to join with.
        left_on : str, list
            Join column(s) of the left DataFrame.
        right_on : str, list
            Join column(s) of the right DataFrame.
        on: str, list
            Join column(s) of both DataFrames. If set, `left_on` and `right_on` should be None.
        suffix : str
            Suffix to append to columns with a duplicate name.

        Returns
        ------- 
        tibble
            Union between the original and the df tibbles. The
            rows that don't match in one of the tibbles will be
            completed with missing values.

        Examples
        --------
        >>> df1.full_join(df2)
        >>> df1.full_join(df2, on = 'x')
        >>> df1.full_join(df2, left_on = 'left_x', right_on = 'x')
        """
        if (left_on == None) & (right_on == None) & (on == None):
            on = list(set(self.names) & set(df.names))
        return super().join(df, on, 'full',
                            left_on = left_on,
                            right_on= right_on,
                            suffix= suffix,
                            coalesce=True).pipe(from_polars)

    def pivot_longer(self,
                     cols = None,
                     names_to = "name",
                     values_to = "value"):
        """
        Pivot data from wide to long

        Parameters
        ----------
        cols : Expr
            List of the columns to pivot. Defaults to all columns.
        names_to : str
            Name of the new "names" column.
        values_to: str
            Name of the new "values" column

        Returns
        ------- 
        tibble
            Original tibble, but in long format.

        Examples
        --------
        >>> df = tp.tibble({'id': ['id1', 'id2'], 'a': [1, 2], 'b': [1, 2]})
        >>> df.pivot_longer(cols = ['a', 'b'])
        >>> df.pivot_longer(cols = ['a', 'b'], names_to = 'stuff', values_to = 'things')
        """
        if cols is None:
            cols = everything()
        if isinstance(cols, dict):
            cols = list(cols.keys())
            
        df_cols = pl.Series(self.names)
        value_vars = self.select(cols).names
        id_vars = df_cols.filter(df_cols.is_in(value_vars).not_()).to_list()
        out = super().melt(id_vars, value_vars, names_to, values_to)
        return out.pipe(from_polars)

    def pivot_wider(self,
                    names_from = 'name',
                    values_from = 'value',
                    id_cols = None,
                    values_fn = 'first', 
                    values_fill = None
                    ):
        """
        Pivot data from long to wide

        Parameters
        ----------
        names_from : str
            Column to get the new column names from.
        values_from : str
            Column to get the new column values from
        id_cols : str, list
            A set of columns that uniquely identifies each observation.
            Defaults to all columns in the data table except for the columns specified in
            `names_from` and `values_from`.
        values_fn : str
            Function for how multiple entries per group should be dealt with.
            Any of 'first', 'count', 'sum', 'max', 'min', 'mean', 'median', 'last'
        values_fill : str
            If values are missing/null, what value should be filled in.
            Can use: "backward", "forward", "mean", "min", "max", "zero", "one"

        Returns
        ------- 
        tibble
            Original tibble, but in wide format.

        Examples
        --------
        >>> df = tp.tibble({'id': [1, 1], 'variable': ['a', 'b'], 'value': [1, 2]})
        >>> df.pivot_wider(names_from = 'variable', values_from = 'value')
        """
        if id_cols == None:
            df_cols = pl.Series(self.names)
            from_cols = self.select(names_from, values_from).names
            id_cols = df_cols.filter(df_cols.is_in(from_cols).not_()).to_list()

        no_id = len(id_cols) == 0

        df_pivot = self.to_polars()
        if no_id:
            id_cols = '___id__'
            df_pivot = self.mutate(___id__ = pl.lit(1)).to_polars()

        out = (
            df_pivot
            .pivot(index=id_cols, on=names_from, values=values_from, aggregate_function=values_fn)
            .pipe(from_polars)
        )

        if values_fill != None:
            new_cols = pl.Series(out.names)
            new_cols = new_cols.filter(~new_cols.is_in(id_cols))
            fill_exprs = [col(new_col).fill_null(values_fill) for new_col in new_cols]
            out = out.mutate(*fill_exprs)

        if no_id: out = out.drop('___id__')

        return out

    def pull(self, var = None):
        """
        Extract a column as a series

        Parameters
        ----------
        var : str
            Name of the column to extract. Defaults to the last column.

        Returns
        ------- 
        Series
            The series will contain the values of the column from `var`.

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3))
        >>> df.pull('a')
        """
        if var == None:
            var = self.names[-1]
        
        return super().get_column(var)

    def pull_dict(self, key, value, sep = ' - '):
        """
        Extract columns as a dictionary

        Parameters
        ----------
        key : str, list of str
            Name of the column(s) whose values become the dictionary keys.
            If a string, the keys are the values of that column. If a
            list, the values of the listed columns are combined row by
            row: joined into a single string when `sep` is a string, or
            collected into a tuple when `sep` is None.

        value : str, list of str
            Name of the column(s) whose values become the dictionary
            values. If a string, the values are the entries of that
            column. If a list, each dictionary value is a list with the
            entries of the listed columns, regardless of `sep`.

        sep : str, None, default=' - '
            Separator used to join the key columns when `key` is a list.
            If None, the keys are tuples.

        Returns
        -------
        dict
            A dictionary mapping each key to the value in the same row.
            If keys are repeated, the last occurrence wins.

        Examples
        --------
        >>> df = tp.tibble({'a': ['x', 'y'], 'b': [1, 2], 'c': [3, 4]})
        >>> df.pull_dict('a', 'b')
        {'x': 1, 'y': 2}
        >>> df.pull_dict(['a', 'b'], 'c')
        {'x - 1': 3, 'y - 2': 4}
        >>> df.pull_dict(['a', 'b'], 'c', sep=None)
        {('x', 1): 3, ('y', 2): 4}
        >>> df.pull_dict('a', ['b', 'c'])
        {'x': [1, 3], 'y': [2, 4]}
        """
        if sep is not None and not isinstance(sep, str):
            raise TypeError(f"'sep' must be a string or None, got {type(sep).__name__}")

        for name, arg in (('key', key), ('value', value)):
            is_str = isinstance(arg, str)
            is_list = (isinstance(arg, (list, tuple)) and len(arg) > 0
                       and all(isinstance(a, str) for a in arg))
            if not (is_str or is_list):
                raise TypeError(f"'{name}' must be a string or a non-empty list "
                                f"of strings with column names")
            for col_name in ([arg] if is_str else arg):
                if col_name not in self.names:
                    raise ValueError(f"Column '{col_name}' not found in the tibble")

        if isinstance(key, str):
            keys = self.pull(key).to_list()
        else:
            rows = zip(*[self.pull(k).to_list() for k in key])
            if sep is None:
                keys = [tuple(row) for row in rows]
            else:
                keys = [sep.join(str(v) for v in row) for row in rows]

        if isinstance(value, str):
            values = self.pull(value).to_list()
        else:
            values = [list(row) for row in zip(*[self.pull(v).to_list() for v in value])]

        return dict(zip(keys, values))

    def relevel(self, x, ref):
        """
        Change the reference level a string or factor and covert to factor

        Inputs
        ------
        x : str
            Variable name

        ref : str
           Reference level

        Returns
        ------- 
        tibble
            The original tibble with the column specified in `x` as
            an ordered factors, with first category specified in `ref`.
        """
        levels = self.pull(x).unique().to_list()
        relevels = [ref] + [l for l in levels if l != ref]
        self = self.mutate(**{x : as_factor(x, relevels)})
        return self
    
    def relocate(self, *args, before = None, after = None):
        """
        Move a column or columns to a new position

        Parameters
        ----------
        *args : str, Expr
            Columns to move

        Returns
        ------- 
        tibble
            Original tibble with columns relocated.

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), 'c': ['a', 'a', 'b']})
        >>> df.relocate('a', before = 'c')
        >>> df.relocate('b', after = 'c')
        """
        cols_all = pl.Series(self.names)
        locs_all = pl.Series(range(len(cols_all)))
        locs_dict = {k:v for k,v in zip(cols_all, locs_all)}
        locs_df = pl.DataFrame(locs_dict, orient = "row")

        cols_relocate = _as_list(args)
        locs_relocate = pl.Series(locs_df.select(cols_relocate).row(0))

        if (len(locs_relocate) == 0):
            return self

        uses_before = before != None
        uses_after = after != None

        if (uses_before & uses_after):
            raise ValueError("Cannot provide both before and after")
        elif (not_(uses_before) & not_(uses_after)):
            before = cols_all[0]
            uses_before = True

        if uses_before:
            before = locs_df.select(before).get_column(before)
            locs_start = locs_all.filter(locs_all < before)
        else:
            after = locs_df.select(after).get_column(after)
            locs_start = locs_all.filter(locs_all <= after)

        locs_start = locs_start.filter(~locs_start.is_in(locs_relocate))
        final_order = pl.concat([locs_start, locs_relocate, locs_all]).unique(maintain_order = True)
        final_order = cols_all[final_order].to_list()

        return self.select(final_order)
   
    def rename(self, columns=None, *args, regex=False, tolower=False, strict=False, **kwargs):
        """
        Rename columns

        Parameters
        ----------
        columns : dict, default None
            Dictionary mapping of old and new names
            {<old name>:<new name>, ...}

        regex : bool, default False
            If True, uses regular expression replacement
            {<matched from>:<matched to>}

        tolower : bool, default False
            If True, convert all to lower case

        Returns
        ------- 
        tibble
            Original tibble with columns renamed.

        Examples
        --------
        >>> df = tp.tibble({'x': range(3), 't': range(3), 'z': ['a', 'a', 'b']})
        >>> df.rename({'x': 'new_x'}) 
        """
        if kwargs:
            columns = (columns or {}) | {old: new for new, old in kwargs.items()}

        if columns is not None and not isinstance(columns, dict):
            dplyr_args = [columns] + list(args)
            assert len(dplyr_args) % 2 == 0, (
                "String rename arguments must be new/old name pairs."
            )
            columns = {
                old: new
                for new, old in zip(dplyr_args[0::2], dplyr_args[1::2])
            }

        assert isinstance(columns, dict) or columns is None,\
            "'columns' must be a dictionary or None."

        if columns is not None:
            if regex:
                self = self.__rename_regexp__(columns)
            else:
                self = super().rename(columns, strict=False).pipe(from_polars)

        if tolower:
            self = self.__rename_tolower__()
        return self

    def __rename_regexp__(self, mapping):
        pattern = next(iter(mapping))
        replacement = next(iter(mapping.values()))
        old = self.names
        new = [re.sub(pattern, replacement, col) for col in self.names]
        mapping = {o:n for o, n in zip(old, new)}
        return self.rename(mapping, regex=False)
        
    def __rename_tolower__(self):
        old = self.names
        new = [col.lower() for col in self.names]
        mapping = {o:n for o, n in zip(old, new)}
        return self.rename(mapping, regex=False)

    def replace_null(self, replace = None):
        """
        Replace null values

        Parameters
        ----------
        replace : dict, str, int, or float
            Dictionary of column/replacement pairs, or values to
            replace null values. If not dict, replace in all columns.
            If replace is a string, it will replace nulls in all
            string columns, and so on.

        Returns
        -------
        tibble
            Original tibble with missing/null values replaced.

        Examples
        --------
        >>> df = tp.tibble({'a': [None, 'abc', 'cde'], 'b':[None, 1, 2], 'c': [None, 1.1, 2.2]})
        >>> df.replace_null({'a': 'New value'})
        >>> df.replace_null({'a': 1})
        >>> df.replace_null({'b': 1})
        >>> df.replace_null({'b': 1.1})
        >>> df.replace_null({'c': 1})
        >>> df.replace_null('a')
        >>> df.replace_null(1)
        >>> df.replace_null(1.1)
        """
        assert replace is not None, "'replace' must be provided."
        assert not isinstance(replace, list), "'replace' cannot be a list."
        
        replace_dict = {}
        if isinstance(replace, str):
            cols = self.select(where("string")).names
            if cols:
                replace_dict = {col:replace for col in cols}

        elif isinstance(replace, float | int):
            cols = self.select(where("numeric")).names
            if cols:
                replace_dict = {col:replace for col in cols}

        elif isinstance(replace, dict):
            replace_dict = replace

        if replace_dict:
            replace_exprs = [pl.col(key).fill_null(value) for key, value in replace_dict.items()]
            res = self.mutate(*replace_exprs)
        else:
            res = self

        return res

    def separate(self, sep_col, into, sep = '_', remove = True):
        """
        Separate a character column into multiple columns

        Parameters
        ----------
        sep_col : str
            Column to split into multiple columns
        into : list
            List of new column names
        sep : str
            Separator to split on. Default to '_'
        remove : bool
            If True removes the input column from the output data frame

        Returns
        -------
        tibble
            Original tibble with a column splitted based on `sep`.

        Examples
        --------
        >>> df = tp.tibble(x = ['a_a', 'b_b', 'c_c'])
        >>> df.separate('x', into = ['left', 'right'])
        """
        into_len = len(into) - 1
        sep_df = (
            self
            .to_polars()
            .select(col(sep_col)
                    .str.split_exact(sep, into_len)
                    .alias("_seps")
                    .struct
                    .rename_fields(into))
            .unnest("_seps")
            .pipe(from_polars)
        )
        out = self.bind_cols(sep_df)
        if remove == True:
            out = out.drop(sep_col)
        return out

    def set_names(self, nm = None):
        """
        Change the column names of the data frame

        Parameters
        ----------
        nm : list
            A list of new names for the data frame

        Examples
        --------
        >>> df = tp.tibble(x = range(3), y = range(3))
        >>> df.set_names(['a', 'b'])
        """
        if nm == None: nm = self.names
        nm = _as_list(nm)
        rename_dict = {k:v for k, v in zip(self.names, nm)}
        return self.rename(rename_dict)
    
    def select(self, *args):
        """
        Select or drop columns

        Parameters
        ----------
        *args : str, list, dict, of combinations of them
            Columns to select. It can combine names, list of names,
            and a dict. If dict, it will rename the columns based
            on the dict.
            It also accepts helper functions:
            - tp.matches(<regex>)
            - tp.contains(<str>)
            - tp.where(<str>)

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), 'abcba': ['a', 'a', 'b']})
        >>> df.select('a', 'b')
        >>> df.select(col('a'), col('b'))
        >>> df.select({'a': 'new name'}, tp.matches("c"))
        >>> df.select(tp.where('numeric'))
        """
        # convert to list if dict.keys or dict.values are used
        cols_to_select = []
        cols_to_rename = {}
        if len(args)==1 and cs.is_selector(*args):
            cols_to_select = self.to_polars().select(*args).columns
        else:
            for arg in args:
                if isinstance(arg, {}.keys().__class__) or\
                   isinstance(arg, {}.values().__class__):
                    cols_to_select += list(arg)

                elif isinstance(arg, dict):
                    cols_to_select += [col for col,_ in arg.items()] 
                    cols_to_rename |= arg 

                elif isinstance(arg, str):
                    cols_to_select += [arg]

                elif isinstance(arg, list):
                    cols_to_select += arg

                elif isinstance(arg, set):
                    cols_to_select += list(arg)

        
        # # rename columns if dict is used
        # cols_dict = [d for d in args if isinstance(d, dict)]
        # if cols_dict:
        #     cols_dict = cols_dict[0]
        #     dict_list = list(cols_dict.values())
        #     self = self.rename(cols_dict)
        # else:
        #     dict_list = []
        
        # # collect str and list elements
        # cols_list = [c for c in args if isinstance(c, str) or isinstance(c, list)]
        # # flatten list
        # cols_list = list(chain.from_iterable((x if isinstance(x, list)
        #                                       else [x] for x in cols_list ))) 

        # # collect dict.keys() or dict.values()
        # cols_dict_keys   = [k for k in args if isinstance( k, type({}.keys()) )]
        # cols_dict_values = [k for k in args if isinstance( k, type({}.values()) )]

        # # collect set
        # cols_set = [s for s in args if isinstance(s, set)]
        # if cols_set:
        #     cols_set = list(cols_set[0])

        # cols = cols_list + dict_list + cols_dict_keys +cols_dict_values +cols_set 

        # remove non-existing columns
        cols_to_select = [col for col in cols_to_select 
                          if col in self.names 
                          or (col.startswith("^") and col.endswith("$"))] 
        # # remove duplicated
        # cols_to_select = list(set(cols_to_select))
        
        # cols = [col for col in cols if col in self.names or
        #         (col.startswith("^") and col.endswith("$"))]
        
        cols = _col_exprs(cols_to_select)
        return super().select(cols).pipe(from_polars).rename(cols_to_rename)

    def slice(self, *args, by = None):
        """
        Grab rows from a data frame

        Parameters
        ----------
        *args : int, list
            Rows to grab
        by : str, list
            Columns to group by

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), 'c': ['a', 'a', 'b']})
        >>> df.slice(0, 1)
        >>> df.slice(0, by = 'c')
        """
        rows = _as_list(args)
        if _uses_by(by):
            df = self.to_polars().group_by(by).map_groups(lambda x: x.select(pl.all().gather(rows)))
        else:
            df = self.to_polars().select(pl.all().gather(rows))
        return df.pipe(from_polars)

    def slice_head(self, n = 5, *, by = None):
        """
        Grab top rows from a data frame

        Parameters
        ----------
        n : int
            Number of rows to grab
        by : str, list
            Columns to group by

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), 'c': ['a', 'a', 'b']})
        >>> df.slice_head(2)
        >>> df.slice_head(1, by = 'c')
        """
        col_order = self.names
        if _uses_by(by):
            df = self.to_polars().group_by(by).head(n)
        else:
            df = self.to_polars().head(n)
        df = df.select(col_order)
        return df.pipe(from_polars)

    def slice_tail(self, n = 5, *, by = None):
        """
        Grab bottom rows from a data frame

        Parameters
        ----------
        n : int
            Number of rows to grab
        by : str, list
            Columns to group by

        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), 'c': ['a', 'a', 'b']})
        >>> df.slice_tail(2)
        >>> df.slice_tail(1, by = 'c')
        """
        col_order = self.names
        if _uses_by(by):
            df = self.to_polars().group_by(by).tail(n)
        else:
            df = self.to_polars().tail(n)
        df = df.select(col_order)
        return df.pipe(from_polars)
    
    def summarise(self, *args,
                  by = None,
                  **kwargs):
        """Alias for `.summarize()`"""
        return self.summarize(*args, by = by, **kwargs)
    
    def summarize(self, *args,
                  by = None,
                  **kwargs):
        """
        Aggregate data with summary statistics

        Parameters
        ----------
        *args : Expr
            Column expressions to add or modify
        by : str, list
            Columns to group by
        **kwargs : Expr
            Column expressions to add or modify

        Returns
        -------
        tibble
            A tibble with the summaries


        Examples
        --------
        >>> df = tp.tibble({'a': range(3), 'b': range(3), 'c': ['a', 'a', 'b']})
        >>> df.summarize(avg_a = tp.mean(tp.col('a')))
        >>> df.summarize(avg_a = tp.mean(tp.col('a')),
        ...              by = 'c')
        >>> df.summarize(avg_a = tp.mean(tp.col('a')),
        ...              max_b = tp.max(tp.col('b')))
        """
        exprs = _as_list(args) + _kwargs_as_exprs(kwargs)
        if _uses_by(by):
            out = self.to_polars().group_by(by).agg(exprs)
        else:
            out = self.to_polars().select(exprs)
        return out.pipe(from_polars)

    def tail(self, n = 5, *, by = None):
        """Alias for `.slice_tail()`"""
        return self.slice_tail(n, by = by)

    def unite(self, col = "_united", unite_cols = [], sep = "_", remove = True):
        """
        Unite multiple columns by pasting strings together

        Parameters
        ----------
        col : str
            Name of the new column
        unite_cols : list
            List of columns to unite
        sep : str
            Separator to use between values
        remove : bool
            If True removes input columns from the data frame

        Examples
        --------
        >>> df = tp.tibble(a = ["a", "a", "a"], b = ["b", "b", "b"], c = range(3))
        >>> df.unite("united_col", unite_cols = ["a", "b"])
        """
        # if len(unite_cols) == 0:
        #     unite_cols = self.names
        # else: 
            # unite_cols = _col_exprs(unite_cols)
            # unite_cols = self.to_polars().select(unite_cols).columns
        out = self.mutate(**{col : str_c([pl.col(c) for c in unite_cols], sep = sep)})
        out = out.relocate(col, before = unite_cols[0])
        if remove == True:
            out = out.drop(unite_cols)
        return out

    def group_by(self, group, *args, **kwargs):
        """
        Takes an existing tibble and converts it into a grouped tibble
        where operations are performed "by group". ungroup() happens
        automatically after the operation is performed.

        Parameters
        ---------- 
        group : str, list
            Variable names to group by.

        Returns
        -------
        tibble
            A regular ungrouped tibble
        """
        res = TibbleGroupBy(self, group, maintain_order=True)
        return res
    
    def nest(self, by, *args, **kwargs):
        """
        Creates a nested tibble

        Parameters
        ----------
        by : list, str
            Columns to nest on

        kwargs :
            data : list of column names
               columns to select to include in the nested data
               If not provided, include all columns except the ones
               used in 'by'

             key : str
               name of the resulting nested column. 

             names_sep : str
                If not provided (default), the names in the nested
                data will come from the former names. If a string,
                the new inner names in the nested dataframe will use
                the outer names with names_sep automatically stripped.
                This makes names_sep roughly
                symmetric between nesting and unnesting.

        Returns
        -------
        tibble
            The resulting tibble with have a column that contains
            nested tibbles

        """
        by = _as_list(by)
        key  = kwargs.get("key", 'data')
        data = kwargs.get("data", [c for c in self.names if c not in by])
        names_sep = kwargs.get("names_sep", None)

        rename_inner = None
        if names_sep is not None:
            prefix = f"{key}{names_sep}"
            rename_inner = {
                name: name.removeprefix(prefix)
                for name in data
            }

        rows = []
        for group_df in self.to_polars().partition_by(by, maintain_order=True):
            nested_df = from_polars(group_df.select(data))
            if rename_inner is not None:
                nested_df = nested_df.rename(rename_inner)
            row = {name: group_df.get_column(name)[0] for name in by}
            row[key] = nested_df
            rows.append(row)

        return tibble(rows)

    def unnest(self, col):
        """
        Unnest a nested tibble
        Parameters
        ----------
        col : str
            Columns to unnest

        Returns
        -------
        tibble
            The nested tibble will be expanded and become unested
            rows of the original tibble.

        """
        assert isinstance(col, str), "'col', must be a string"
        # not run: error if nested df has different columns
        # out = (self
        #        .mutate(**{
        #            col : pl.col(col).map_elements(lambda d: d.to_struct())
        #        })
        #        .to_polars()
        #        .explode(col)
        #        .unnest(col)
        #        )
        # return out.pipe(from_polars)
        out = tibble()
        for row in self.to_polars().iter_rows(named=True):
            if isinstance(row[col], tibble):
                n = row[col].nrow
            elif isinstance(row[col], list):
                n = len(row[col])
            ids = {c:v for c, v in row.items() if c not in col}
            cols = list(ids.keys())
            df_ids = from_polars(pl.DataFrame(ids)
                                 .with_columns(pl.col(cols) .repeat_by(n))
                                 .explode(cols))
            out = out.bind_rows(df_ids.bind_cols(row[col]))
        out = self.__unnest_cast__(self, out)
        return out

    def __unnest_cast__(self, df_source, df_target):
        # """
        # Align the types of columns in df_target to match categorical and enum columns from df_source,
        # preserving the original column order.

        # Parameters:
        #     df_source: DataFrame containing categorical and enum columns.
        #     df_target: DataFrame whose column types need to be aligned.

        # Returns:
        #     A new DataFrame with types aligned to match df_source for categorical and enum columns,
        #     preserving column order.
        # """
        df_source = df_source.to_polars()
        df_target = df_target.to_polars()
        cat_enum_cols = [
            col for col, dtype in zip(df_source.columns, df_source.dtypes)
            if dtype in [pl.Categorical, pl.Enum]
        ]

        for col in cat_enum_cols:
            if col in df_target.columns:
                if df_source.schema[col] == pl.Categorical:
                    df_target = df_target.with_columns(pl.col(col).cast(pl.Categorical))
                elif isinstance(df_source.schema[col], pl.Enum):
                    enum_dtype = df_source.schema[col]
                    df_target = df_target.with_columns(pl.col(col).cast(enum_dtype))

        return from_polars(df_target.select(df_target.columns))

    def crossing(self, *args, flatten_dict=False, format='wide',
                 long_colnames=None, **kwargs):
        """
        Expands the existing tibble for each value of the
        variables used in the `crossing()` argument. See Returns.

        Parameters
        ----------
        *args : list or dict
            One unamed list is accepted. Dictionaries are also accepted:
            each key will be a variable name and its values will be
            in the expanded tibble. See `flatten_dict`.

        flatten_dict : bool
            If False (default), list elements in the dictionary values
            are kept as list elements of the rows (e.g., [['a'], ['x', 'z']]
            crosses ['a'] and ['x', 'z']). If True, nested lists are
            flattened (e.g., [['a'], ['x', 'z']] crosses 'a', 'x', and 'z').

        format : str
            Either 'wide' (default) or 'long'. If 'wide', each variable
            (dictionary key or keyword) becomes a column, and the rows
            contain all combinations of their values. If 'long', two
            columns are created instead: one with the variable names
            (dictionary keys or keywords) and one with their values. The
            original tibble is replicated for each (name, value) pair.
            If the values of different variables have different types,
            they are cast to string. If some values are lists and others
            are not (see `flatten_dict`), the non-list values are wrapped
            in lists so that the values column is a list column.

        long_colnames : list or tuple of two str, optional
            Names of the two columns created when `format='long'`.
            Default is None, which uses 'key' and 'values'. If a name
            already exists in the tibble, a numeric suffix is added to
            both names (e.g., 'key1' and 'values1') to avoid conflicts.
            Ignored when `format='wide'`.

        *kwargs : list
            keyword will be the variable name, and the values in the list
            will be in the expanded tibble
            
        Returns
        ------- 
        tibble
            A tibble with varibles containing all combinations of the
            values in the arguments passed to `crossing()`. The original
            tibble will be replicated for each unique combination.

        Examples
        -------- 
        >>> df = tp.tibble({'a': [1, 2], "b": [3, 5]})
        >>> df
        shape: (2, 2)
        ┌───────────┐
        │   a     b │
        │ i64   i64 │
        ╞═══════════╡
        │   1     3 │
        │   2     5 │
        └───────────┘
        >>> df.crossing(c = ['a', 'b', 'c'])
        shape: (6, 3)
        ┌─────────────────┐
        │   a     b   c   │
        │ i64   i64   str │
        ╞═════════════════╡
        │   1     3   a   │
        │   1     3   b   │
        │   1     3   c   │
        │   2     5   a   │
        │   2     5   b   │
        │   2     5   c   │
        └─────────────────┘
        >>> d = {'d1': [2, 3], 'd2': [['a'], ['x', 'z']]}
        >>> tp.tibble().crossing(d)
        shape: (4, 2)
        ┌──────────────────────┐
        │  d1   d2             │
        │ i64   list[str]      │
        ╞══════════════════════╡
        │   2   ["a"]          │
        │   2   ["x", "z"]     │
        │   3   ["a"]          │
        │   3   ["x", "z"]     │
        └──────────────────────┘
        >>> tp.tibble().crossing(d, flatten_dict=True)
        shape: (6, 2)
        ┌───────────┐
        │  d1   d2  │
        │ i64   str │
        ╞═══════════╡
        │   2   a   │
        │   2   x   │
        │   2   z   │
        │   3   a   │
        │   3   x   │
        │   3   z   │
        └───────────┘
        >>> tp.tibble().crossing(d, flatten_dict=True, format='long')
        shape: (5, 2)
        ┌──────────────┐
        │ key   values │
        │ str   str    │
        ╞══════════════╡
        │ d1    2      │
        │ d1    3      │
        │ d2    a      │
        │ d2    x      │
        │ d2    z      │
        └──────────────┘
        >>> tp.tibble().crossing(d, flatten_dict=True, format='long',
        ...                      long_colnames=['variable', 'value'])
        shape: (5, 2)
        ┌───────────────────┐
        │ variable   value  │
        │ str        str    │
        ╞═══════════════════╡
        │ d1         2      │
        │ d1         3      │
        │ d2         a      │
        │ d2         x      │
        │ d2         z      │
        └───────────────────┘
        """
        if format not in ('wide', 'long'):
            raise ValueError(f"format must be 'wide' or 'long', got {format!r}")
        if long_colnames is None:
            long_colnames = ('key', 'values')
        long_colnames = _as_list(long_colnames)
        if len(long_colnames) != 2 or not all(isinstance(c, str) for c in long_colnames):
            raise ValueError("long_colnames must be a list or tuple of two strings")

        crossing_vars = {}
        exprs = []
        for arg in args:
            if isinstance(arg, dict):
                for var, values in arg.items():
                    if flatten_dict:
                        # [['a'], ['x', 'z']] crosses 'a', 'x', and 'z'
                        values = list(chain.from_iterable(
                            v if isinstance(v, (list, tuple)) else [v]
                            for v in _as_list(values)))
                    crossing_vars[var] = values
            else:
                exprs.append(arg)
        crossing_vars.update(kwargs)

        if format == 'wide':
            out = self.mutate(*exprs, **crossing_vars).to_polars()
            for var,_ in crossing_vars.items():
                out = out.explode(var)
            return out.pipe(from_polars)

        # format == 'long'
        out = self.mutate(*exprs).to_polars()
        key_col, val_col = long_colnames
        existing = set(out.columns)
        if key_col in existing or val_col in existing:
            n = 1
            while f"{key_col}{n}" in existing or f"{val_col}{n}" in existing:
                n += 1
            key_col, val_col = f"{key_col}{n}", f"{val_col}{n}"
        keys, vals = [], []
        for var, values in crossing_vars.items():
            # do not use _as_list here: it flattens one level of nesting,
            # but nested lists must be kept when flatten_dict=False
            if isinstance(values, pl.Series):
                values = values.to_list()
            elif isinstance(values, (list, tuple)):
                values = list(values)
            else:
                values = [values]
            keys.extend([var] * len(values))
            vals.extend(values)
        # if lists and scalars are mixed, polars would create an Object
        # column; wrap the scalars in lists to keep a list column instead
        is_list = [isinstance(v, (list, tuple)) for v in vals]
        if any(is_list) and not all(is_list):
            vals = [v if isinstance(v, (list, tuple)) else [v] for v in vals]
        long_df = pl.DataFrame([
            pl.Series(key_col, keys, dtype=pl.String),
            # strict=False casts values of mixed types to string
            pl.Series(val_col, vals, strict=False),
        ])
        if out.height == 0 and out.width == 0:
            return long_df.pipe(from_polars)
        return out.join(long_df, how='cross').pipe(from_polars)

    def glimpse(self, regex='.'):
        """
        Print compact information about the data

        Parameters
        ----------
        regex : str, list, dict
            Return information of the variables that match the regular 
            expression, the list, or the dictionary. If dictionary is 
            used, the variable names must be the dictionary keys.

        Returns
        -------
        None

        """
        assert isinstance(regex, str) or\
            isinstance(regex, list) or\
            isinstance(regex, dict), "regex must be a list, dict, or regular expression"
        
        # if isinstance(regex, str):
        #     df = self.select(regex=regex)
        # elif isinstance(regex, dict):
        #     df = self.select(names=list(regex.keys()))
        # else:
        #     df = self.select(names=regex)
        print(f"Columns matching pattern '{regex}':")
        df = self.select(matches(regex)).to_pandas()
        size_col=80
        header_var = 'Var'
        header_type = 'Type'
        header_uniq = 'Uniq'
        header_missing = 'Miss'
        header_missing_perc = '(%)'
        header_head = 'Head'
        # 
        length_col  = np.max([len(header_var)] +
                             [len(col) for col  in df.columns])
        length_type = np.max([len(header_type)] +
                             [len(col) for col  in
                              df.dtypes.astype(str).values]) + 2
        def _n_unique(s):
            try:
                return len(pd.unique(s))
            except TypeError:
                # unhashable values (e.g., nested tibbles, lists)
                return len({repr(v) for v in s})
        n_uniques = {col: _n_unique(df[col]) for col in df.columns}
        length_nvalues = np.max([len(header_uniq),
                                 len(str(np.max([0] + list(n_uniques.values()))))])
        length_missing = np.max([len(header_missing)] +
                                df.isna().sum().astype(str).apply(len).tolist())
        try:
            length_missing_perc = np.max([len(header_missing_perc), 
                                            len((100*df.isna().sum()/df.shape[0])
                                                .max().astype(int)
                                                .astype(str))+2]
                                           )
        except:
            length_missing_perc = 3

        length_head = size_col - (length_col + length_type + length_nvalues + length_missing )
        # 
        header = (f"{header_var:>{length_col}s} "+
                  f"{header_type:{length_type}s}"+
                  f"{header_uniq:>{length_nvalues}s} "+
                  f"{header_missing:>{length_missing}s} "+
                  f"{header_missing_perc:>{length_missing_perc}s} "+
                  f"{header_head:{length_head}s}")
        print(header)
        hline = "-"*size_col
        # print(hline)
        for col in df.columns:
            dtype = str(df[col].dtype)
            nvalues = n_uniques[col]
            missings = df[col].isna().sum()
            missings_perc = str(int(100*missings/self.nrow))+"%"
            # 
            is_table = lambda v: isinstance(v, (tibble, pl.DataFrame, pd.DataFrame))
            if df[col].dtype == object and any(is_table(v) for v in df[col]):
                # nested tables: show compact summaries instead of full prints
                vals = '[' + ' '.join(f"<tibble {v.nrow}x{v.ncol}>"
                                      if isinstance(v, tibble)
                                      else f"<{type(v).__name__} {v.shape[0]}x{v.shape[1]}>"
                                      if is_table(v)
                                      else repr(v)
                                      for v in df[col]) + ']'
            else:
                vals = str(df[col].to_numpy())
            if len(vals) > length_head:
                vals = vals[:length_head] + '...'
            # 
            print(f"{col:>{length_col}.{length_col}s} "+
                  f"{'<'+dtype+'>':{length_type}.{length_type}s}"+
                  f"{nvalues:>{length_nvalues}d} "+
                  f"{missings:>{length_missing}d}"+
                  f"{missings_perc:>{length_missing_perc}s} "
                  f"{vals:.{length_head+3}s}")
        # print(hline)
        # print(header)
        print('')
        print(f"[Rows: {self.nrow}; Columns {self.ncol}]")
        return None

    def colnames(self, regex=None, type=None):
        """
        Return the names of columns that match a regular expression,
        or a variable type

        Parameters
        ----------
        regex: string
            A regular expression. Column names matching the expression
            are included in the list returned by the function.
        
        type: str or list
            A string or list of strings with the types. The types
            accepted are the same accepted by the tidypolars4sci.where()
            function. Names of columns matching the types
            are included in the list returned by the function.

        Returns
        -------
        List
            List with column names
            
        """
        assert isinstance(regex, str) or regex is None, (
            "'regex' must be None or a string")

        assert isinstance(type, str | list) or type is None, (
            "'type' must be None, a list, or a string")

        cols = []

        if regex:
            cols += self.select(matches(regex)).names

        if type:
            type = [type] if isinstance(type, str) else type
            for t in type:
                cols += self.select(where(t)).names

        cols = list(set(cols))

        return cols

    # Not tidy functions, but useful from pandas/polars 
    # -------------------------------------------------
    def __replace_expand_ranges__(self, d):
        if not isinstance(d, dict):
            return d

        expanded = {}
        for key, val in d.items():
            # Recursively process nested dictionaries first
            val = self.__replace_expand_ranges__(val)

            # Check if the key is a range object
            if isinstance(key, range):
                for sub_key in key:
                    expanded[sub_key] = val
            else:
                expanded[key] = val
        return expanded

    def replace(self, rep, regex=False, fill_missing_labels=True, strict=False):
        """
        Replace method from polars pandas. Replaces values of a column.

        Parameters
        ----------
        rep : dict
            Format to use polars' replace:
                {<varname>:{<old value>:<new value>, ...}}
            Format to use pandas' replace:
                {<old value>:<new value>, ...}
            Range is accepted as key:
                {<varname>:{range(, ):<new value>, ...}}

        regex : bool
            If true, replace using regular expression. It uses pandas
            replace()

        fill_missing_labels : bool
            If True and a replacement dictionary does not include all
            original values, unmatched values are converted to strings
            and used as their own labels.

        strict : bool, default False
            Only applies when ``rep`` is keyed by variable names
            ({<varname>:{...}}). If False, variable names in ``rep``
            that are not in the data are ignored. If True, raise an
            error if any of them is not in the data.

        Returns
        -------
        tibble
            Original tibble with values of columns replaced based on
            rep`.
        """
        # handle variable names in rep that are not in the data
        missing_vars = [var for var, value in rep.items()
                        if isinstance(value, dict) and var not in self.names]
        if missing_vars:
            if strict:
                raise ValueError(f"Variable(s) not found in the data: {missing_vars}")
            rep = {var: value for var, value in rep.items() if var not in missing_vars}
            if not rep:
                return self

        if regex or not all(isinstance(value, dict) for value in rep.values()):
            engine = 'pandas'
        else:
            engine = 'polars'

        # expand rep dict in case range() used as key
        rep = self.__replace_expand_ranges__(rep)
            
        if engine=='polars':
            out = self.to_polars()
            for var, rep in rep.items():
                if fill_missing_labels:
                    out = out.with_columns(**{
                        var : pl.col(var).replace_strict(
                            rep,
                            default=pl.col(var).cast(pl.Utf8),
                            return_dtype=pl.Utf8
                        )
                    })
                else:
                    try:
                        out = out.with_columns(**{var : pl.col(var).replace(rep)})
                    except :
                        out = out.with_columns(**{var : pl.col(var).replace_strict(rep)})
            out = out.pipe(from_polars)
        else:
            out = self.to_pandas()
            if fill_missing_labels and isinstance(rep, dict) and not regex:
                for var in out.columns:
                    if out[var].isin(rep.keys()).any():
                        out[var] = out[var].map(lambda x: rep.get(x, str(x)))
            else:
                out = out.replace(to_replace=rep, regex=regex)
            out = out.pipe(from_pandas)
                    
        return out
        
    def print(self, n=1000, ncols=1000, str_length=1000, digits=2):
        """
        Print the DataFrame

        Parameters
        ----------
        n : int, default=1000
            Number of rows to print

        ncols : int, default=1000
            Number of columns to print

        str_length : int, default=1000
            Maximum length of the strings.

        Returns
        -------
        None
        """
        with pl.Config(set_tbl_rows=n,
                       set_tbl_cols=ncols,
                       float_precision=digits,
                       fmt_str_lengths=str_length):
            print(self)

    def iterrows(self):
        yield from self.to_polars().iter_rows(named=True)
        
    # Statistics 
    # ----------
    def descriptive_statistics(self, vars=None, groups=None,
                               include_categorical=True,
                               include_type=False,
                               stats=['N', 'Missing (%)', 'Mean', 'Std.Dev.',
                                      'Min', '25%', '50%', '75%', 'Max']):
        """
        Compute descriptive statistics for numerical variables and optionally
        frequency statistics for categorical variables, with support for grouping.

        Parameters
        ----------
        vars : str, list, dict, or None, default None
            The variables for which to compute statistics.

            * If None, all variables in the dataset (as given by `self.names`) are used.
            * If a string, it is interpreted as a single variable name.
            * If a list, each element is treated as a variable name.
            * If a dict, keys are variable names and values are their labels.

        groups : str, list, dict, or None, default None
            Variable(s) to group by when computing statistics.

            * If None, overall statistics are computed.
            * If a string, it is interpreted as a single grouping variable.
            * If a list, each element is treated as a grouping variable.
            * If a dict, keys are grouping variable names and values are their labels.

        include_categorical : bool, default True
            Whether to include frequency statistics for categorical variables in the output.
        include_type : bool, default False
            If True, adds a column indicating the variable type ("Num" for numerical, "Cat" for categorical).
        stats : str or list, default ['N', 'Missing (%)', 'Mean', 'Std.Dev.', 'Min', '25%', '50%', '75%', 'Max']
            Statistics to keep in the output, in the order given. Any subset
            of the default names can be used; a single name can be passed as
            a string. The statistics are always computed in full and only
            the selected columns are returned, so the values are the same
            regardless of the subset chosen. Statistics that do not apply
            to the variables in the output (e.g., 'Min' when only
            categorical variables are requested) are silently omitted.

        Returns
        -------
        tibble
            A tibble containing the descriptive statistics.
            For numerical variables, the available statistics are:

            * N: count of non-missing values
            * Missing (%): percentage of missing values
            * Mean: average value
            * Std.Dev.: standard deviation
            * Min: minimum value
            * 25%: first quartile
            * 50%: median
            * 75%: third quartile
            * Max: maximum value

            If grouping is specified, these statistics are computed for each group.
            When `include_categorical` is True, frequency statistics for categorical variables are appended
            to the result.
        """
        assert isinstance(vars, str) or isinstance(vars, list) or \
            isinstance(vars, dict) or vars is None, \
            "'vars' must be a string, dict, or list"
        assert isinstance(groups, str) or isinstance(groups, list) or \
            isinstance(groups, dict) or groups is None, \
            "'groups' must be a string, dict, or list"
        assert isinstance(stats, str) or isinstance(stats, (list, tuple)), \
            "'stats' must be a string or a list"

        stats_available = ['N', 'Missing (%)', 'Mean', 'Std.Dev.',
                           'Min', '25%', '50%', '75%', 'Max']
        if isinstance(stats, str):
            stats = [stats]
        stats = list(stats)
        stats_unknown = [s for s in stats if s not in stats_available]
        assert not stats_unknown, (
            f"Unknown statistic(s) in 'stats': {stats_unknown}. "
            f"Available: {stats_available}")

        if vars is None:
            vars = {v:v for v in self.names}
        elif isinstance(vars, str):
            vars = {vars:vars}
        elif isinstance(vars, list):
            vars = {v:v for v in vars}

        if isinstance(groups, str):
            groups = {groups:groups}
        elif isinstance(groups, list):
            groups = {g:g for g in groups}
        
        if isinstance(groups, dict):
            for g in groups.keys():
                vars.pop(g, None)

        # select only numerical
        vars_num = {var:label for var, label in vars.items() if
                    self.to_polars().schema[var].is_numeric()}
        # select only numerical
        vars_cat = {var:label for var, label in vars.items() if
                    not self.to_polars().schema[var].is_numeric()}

        # statistics are computed per variable on its own non-missing
        # values; only rows with missing group values are dropped, since
        # they cannot be assigned to a group
        data_num = self
        if groups is not None:
            data_num = self.drop_null(*groups.keys())

        # compute statistics for numerical variables
        if not vars_num:
            # no numerical variables requested; start from an empty table
            # and let the categorical block (if any) fill it
            res = tibble()
        else:
            if groups is None:
                res = self.__descriptive_statistics__(data_num, vars_num)
            else:
                res = tibble()
                nested = (
                    data_num
                    .select(vars_num | groups)
                    .nest(list(groups.values()))
                )
                for row in nested.iterrows():
                    group_values = {group: row[group] for group in groups.values()}
                    summary = (
                        self.__descriptive_statistics__(row['data'], vars=vars_num)
                        .mutate(**group_values)
                        .relocate(list(groups.values()), before='Variable')
                    )
                    res = res.bind_rows(summary)

            res = (res
                   .mutate(null_count = 100*pl.col("null_count")/
                           (pl.col("null_count") + pl.col("count")),
                           count = as_integer('count'))
                   .rename({"count":'N',
                            'null_count':'Missing (%)',
                            "mean":"Mean",
                            'std':'Std.Dev.',
                            'min':"Min",
                            'max':'Max'
                            })
                   )
            if include_type:
                res = res.mutate(Type='Num')

        # compute statistics for categorical variables
        if vars_cat and include_categorical: 
            res_cat = tibble()
            for var_cat, label in vars_cat.items():
                res_cat = res_cat.bind_rows(
                    self
                    .freq({var_cat:label}, groups=groups)
                    .drop('low', 'high')
                    .rename({'Freq':"Mean",
                             label:'Variable'})
                    .mutate(Variable = label + " ("+pl.col("Variable")+")")
                    .replace_null({'Variable': label + " (Missing)"})
                )
            if include_type:
                    res_cat = res_cat.mutate(Type='Cat')
            res = res.bind_rows(res_cat)

        if 'Variable' in res.names:
            # keep only the requested statistics; grouping variables,
            # 'Variable', and 'Type' are always kept
            group_labels = list(groups.values()) if groups else []
            keep = group_labels + ['Variable'] + stats + ['Type']
            res = res.select([c for c in keep if c in res.names])
            res = res.arrange('Variable')
        return res

    def __descriptive_statistics__(self, data, vars=None):
            res = (data
                   .select(vars)
                   .to_polars()
                   .describe()
                   .pipe(from_polars)
                   .pivot_longer(cols=list(vars.values()), names_to='Variable', values_to='value')
                   .pivot_wider(names_from='statistic', values_from='value')
                   )
            return res

    def freq(self, vars=None, groups=None, na_rm=False, na_label=None,
             alpha=0.05, tail='one-sided', weights=None):
        """
        Compute frequency table.

        Parameters
        ----------
        vars : str, list, or dict
            Variables to return their values frequencies. 
            If a dict is provided, the key should be the variable name
            and the values the variable label for the output

        groups : str, list, dict, or None, optional
            Variable names to condition marginal frequencies on. 
            If a dict is provided, the key should be the variable name
            and the values the variable label for the output
            Defaults to None (no grouping).

        na_rm : bool, optional
            Whether to include NAs in the calculation. Defaults to False.

        na_label : str
            Label to use for the NA values

        alpha: float
            The alpha-level for the confidence interval'

        tail : str[one-sided, two-sided]
            Use one-sided or two-sided tails for the confidence interval

        weights : str, optional
            Name of the column containing survey weights. When provided,
            proportions and frequencies are computed from weighted totals.
        
        Returns
        -------
        tibble
            A tibble with relative frequencies and counts.
        """
        assert vars, "Parameter 'vars' not informed."
        assert isinstance(groups, str) or \
            isinstance(groups, list) or\
            isinstance(groups, dict) or\
            groups is None, "Incorrect 'groups' argument format. See documentation."
        assert isinstance(weights, str) or weights is None, (
            "Incorrect 'weights' argument format. Use a column name or None.")
        assert weights is None or weights in self.names, (
            "'weights' must name a column in the tibble.")
            
        vars_all = []

        if groups is None:
            groups = {}
        elif isinstance(groups, str):
            groups = {groups:groups}
        elif isinstance(groups, list):
            groups = {g:g for g in groups}
        vars_all += list(groups.keys())

        if vars is None:
            vars = {v:v for v in self.names}
        elif isinstance(vars, str):
            vars = {vars:vars}
        elif isinstance(vars, list):
            vars = {v:v for v in vars}
        vars_all += list(vars.keys())

        assert weights is None or weights not in vars_all, (
            "'weights' must name a column that is not included in 'vars' or 'groups'.")

        # labels = False
        # if isinstance(vars, str):
        #     vars = [vars]
        # elif isinstance(vars, dict):
        #     labels = True
        #     vars_labels = vars
        #     vars = list(vars.keys())
        # elif type(vars) is {}.keys().__class__:
        #     vars = list(vars)

        # if groups and not isinstance(groups, list):
        #     groups = [groups]
        # if groups:
        #     vars = groups + vars

        weight_col = "__tp_weight__"
        weighted_n_col = "__tp_weighted_n__"
        while weight_col in self.names or weight_col in vars_all:
            weight_col = "_" + weight_col
        while weighted_n_col in self.names or weighted_n_col in vars_all:
            weighted_n_col = "_" + weighted_n_col

        select_cols = vars_all.copy()
        if weights is not None and weights not in select_cols:
            select_cols.append(weights)

        res=self.select(select_cols)
        if weights is not None:
            res = res.rename({weights: weight_col}, tolower=False)
        
        if not na_rm:
            if na_label is not None:
                res=res.replace_null({var:na_label for var in vars})
        else:
            res=res.drop_null()

        if weights is None:
            summarize_exprs = {"n": n()}
            proportion_col = "n"
        else:
            summarize_exprs = {"n": n(), weighted_n_col: pl.col(weight_col).sum()}
            proportion_col = weighted_n_col
    
        if not groups:
            res=(res
                   .group_by(vars_all)
                 .summarize(**summarize_exprs)
                 .mutate(
                       p     = pl.col(proportion_col)/pl.col(proportion_col).sum(),
                       freq  = 100*pl.col("p"),
                       stdev = 100*np.sqrt((pl.col('p')*(1-pl.col('p')))/pl.col(proportion_col))
                 )
            )
            # for var in vars:
            #     res = self.__tab_reorder_na__(res, var, na_label)
        else:
            res = (res
                   .group_by(vars_all)
                   .summarize(**summarize_exprs)
                   .group_by(list(groups.keys()))
                   .mutate(
                       p     = pl.col(proportion_col)/pl.col(proportion_col).sum(),
                       freq  = 100*pl.col("p"),
                       stdev = 100*np.sqrt((pl.col('p')*(1-pl.col('p')))/pl.col(proportion_col))
                   )
            )

        # vars.reverse()
        alpha_sided = alpha/2 if tail == 'two-sided' else alpha
        z = qnorm.ppf(1 - alpha_sided, loc=0, scale=1)
        drop_cols = ['p']
        if weights is not None:
            drop_cols.append(weighted_n_col)
        res = res.drop(drop_cols)
        res = (
            res
            .mutate(n = as_integer('n'),
                    low  = pl.col('freq') - z*pl.col('stdev'),
                    high = pl.col('freq') + z*pl.col('stdev'))
            .rename({'n':'N',
                     'stdev':'Std.Dev.',
                     'freq':'Freq'}, tolower=False)
            .arrange(list(vars.keys()))
        )

        res = res.rename(vars | groups)
        return res

    def tab(self, row, col, groups=None,
            margins=True, normalize='all',#row/columns
            margins_name='Total', stat='both',
            na_rm=True, na_label='NA', digits=2):
        """
        Create a 2x2 contingency table for two categorical variables, with optional grouping,
        margins, and normalization.

        Parameters
        ----------
        row : str
            Name of the variable to be used for the rows of the table.
        col : str
            Name of the variable to be used for the columns of the table.
        groups : str or list of str, optional
            Variable name(s) to use as grouping variables. When provided, a separate 2x2 table
            is generated for each group.
        margins : bool, default True
            If True, include row and column totals (margins) in the table.
        normalize : {'all', 'row', 'columns'}, default 'all'
            Specifies how to compute the marginal percentages in each cell:
              - 'all': percentages computed over the entire table.
              - 'row': percentages computed across each row.
              - 'columns': percentages computed down each column.
        margins_name : str, default 'Total'
            Name to assign to the row and column totals.
        stat : {'both', 'perc', 'n'}, default 'both'
            Determines the statistic to display in each cell:
              - 'both': returns both percentages and sample size.
              - 'perc': returns percentages only.
              - 'n': returns sample size only.
        na_rm : bool, default True
            If True, remove rows with missing values in the `row` or `col` variables.
        na_label : str, default 'NA'
            Label to use for missing values when `na_rm` is False.
        digits : int, default 2
            Number of digits to round the percentages to.

        Returns
        -------
        tibble
            A contingency table as a tibble. The table contains counts and/or percentages as specified
            by the `stat` parameter, includes margins if requested, and is formatted with group headers
            when grouping variables are provided.
        """
        tab = self.select(row, col, groups).mutate(**{row:as_character(row),
                                                      col:as_character(col)})
        vars_row = row
        vars_col = col
        if na_rm:
            tab = tab.drop_null()
        else:
            repl = {var:na_label for var in [row, col]}
            tab = tab.replace_null(repl)
        tab = tab.to_pandas()
        if groups:
            groups = [groups] if isinstance(groups, str) else groups
            ngroups=len(groups)
            resn = self.__tab_groups__(tab, vars_row, vars_col, normalize=False,
                                       margins=margins, margins_name=margins_name,
                                       groups=groups)
            resp = self.__tab_groups__(tab, vars_row, vars_col, normalize,
                                       margins, margins_name, groups)
        else:
            ngroups=0
            resn = self.__tab__(tab, vars_row, vars_col, normalize=False,
                                margins=margins, margins_name=margins_name)
            resp = self.__tab__(tab, vars_row, vars_col, normalize=normalize,
                                margins=margins, margins_name=margins_name)
        colsn=resn.columns[ngroups+1:]
        colsp=resp.columns[ngroups+1:]
        res=resp.iloc[:,0:ngroups+1]

        if stat=='both':
            for coln, colp in zip(colsn, colsp):
                col = [f"{round(100*p, digits)} % ({n})" for p,n
                       in zip(resp[colp], resn[coln])]
                res = res.assign(**{coln:col})
        elif stat=='perc':
            for colp in colsp:
                res = res.assign(**{str(colp):100*resp[colp]})
        else:
            res = resn.copy()
        if margins and margins_name in res.columns:
            res = res[[name for name in res.columns if name != margins_name] + [margins_name]]
        # Group columns using varname as label
        ncat = len(tab[vars_col].unique())
        ngroups = 0 if not groups else len(groups)
        col_groups = ['']*(ngroups+1) + [vars_col]*ncat+['']
        col_ix = pd.MultiIndex.from_arrays([col_groups, res.columns])
        res.columns = col_ix
        res.columns.names = ['', '']
        res.columns.name = ''
        res.columns = [col[1] for col in res.columns]
        res = self.__tab_reorder_na__(res, row, na_label)
        return from_pandas(res)

    def __tab__(self, tab, row, col, normalize='all', margins=True, margins_name='Total'):
        if normalize=='row':
            normalize='index'
        if normalize=='column' or normalize=='col':
            normalize='columns'
        res = pd.crosstab(index=[tab[row]],
                          columns=[tab[col]],
                          margins=margins, margins_name=margins_name,
                          normalize=normalize)
        res = res.reset_index(drop=False)
        return res

    def __tab_groups__(self, tab, vars_row, vars_col, normalize,
                       margins, margins_name, groups):
        res = (tab
               .groupby(groups)
               .apply(self.__tab__,
                      vars_row, vars_col, normalize, margins, margins_name)
               .reset_index(drop=False)
        )
        cols = [col for cidx, col in enumerate(list(res.columns) ) if
                not bool(re.search(pattern='^level_[0-9]$', string=col))]
        res=res.filter(cols)
        return res

    def __tab_reorder_na__(self, tab, row, na_label):
        tab = from_pandas(tab).to_polars()
        # Check if "Total" column exists and place "AB" before it
        if na_label in tab.columns:
            if "Total" in tab.columns:
                total_index = tab.columns.index("Total")
                columns = tab.columns[:total_index] + [na_label] + tab.columns[total_index:]
                if na_label in tab.columns:
                    columns.remove(na_label)  # Avoid duplication of "AB"
                tab = tab.select(columns)
          
        # Check if "Total" row exists and move "ABC" before it
        if na_label in tab[row]:
            na_row = tab.filter(tab[row] == na_label)
            non_na_rows = tab.filter(tab[row] != na_label)
            if "Total" in tab[row].to_list():
                total_row_index = non_na_rows[row].to_list().index("Total")
                before_total_rows = non_na_rows[:total_row_index]
                after_total_rows = non_na_rows[total_row_index:]
                tab = pl.concat([before_total_rows, na_row, after_total_rows], how="vertical")
          
            else:
                tab = pl.concat([non_na_rows, na_row], how="vertical")
        return tab.to_pandas()

    # Exporting table 
    # ---------------
    def save_data(self, fn, copies=None, sep=None, kws_latex=None, *args, **kws):
        """
        Save data based on the filename.

        Parameters
        ----------
        fn : callable, str
            Path and filename

        copies : list of str
            List with strings with the file extensions. Copies of the
            file are saved based on the extension, using the same
            filename and path used in "``fn``".

        sep: str (optional)
            Set the column separator to export to text-like files (.csv,
            .tsv, .txt, etc.). Defaults depend on the extension and match
            the ones used by read_data(), so saved files are read back
            with the right column types.

        kws_latex : dict
            Arguments of to_latex(). See tibble.to_latex()
         
        Notes
        -----
        *args and **kws are arguments used in underlying method used
        to save the file, which is based on the file extension.

        * .tex => tidypolars4sci.tibble.to_latex

        * .csv => polars.write_csv   (uses sep=';' as default)
        * .tsv => polars.write_csv   (uses sep='\t' as default)
        * .txt => polars.write_csv   (uses sep='\t' as default)
        * .dat => polars.write_csv   (uses sep=' ' as default)

        * .xls  => polars.write_excel
        * .xlsx => polars.write_excel

        * .dta => pandas.DataFrame.to_stata

        * .parquet => polars.write_parquet


        Use silently=True to save quietly (Default False).


        """
        assert fn, "Filename (fn) must be provided."

        silently = kws.get("silently", False)
        fn = _expand_to_full_path_or_url(fn)
        fn_base, ext = os.path.splitext(fn)
        folder = os.path.dirname(fn)

        assert ext, "File extension (.csv, .tex, .xlsx, etc.) must be provided."


        copies = copies or kws.get("copies", [])
        copies = copies if isinstance(copies, list) else [copies]

        ext = ext.replace('.', '')
        copies = [c.replace('.', '') for c in copies]
        ext_to_save = set([ext] + copies)
        kws['fn'] = fn_base
        kws['sep'] = sep

        AVAILABE_FORMATS = __get_accepted_output_formats__(_print=False)

        for ext in ext_to_save:
            kws['ext'] = ext
            if ext in AVAILABE_FORMATS['csv-like']:
                self.to_csv(*args, **kws)

            if ext in AVAILABE_FORMATS['excel-like']:
                self.to_excel(*args, **kws)

            if ext in AVAILABE_FORMATS['Stata files']:
                self.to_dta(*args, **kws)

            if ext in AVAILABE_FORMATS['parquet']:
                self.to_parquet(*args, **kws)

            if ext in AVAILABE_FORMATS['latex']:
                kws_latex = kws_latex or {}
                fn = f"{fn_base}.{ext}"

                print(f"Saving {os.path.basename(fn)}...", end='') if not silently else None
                self.to_latex(fn=fn, *args, **kws_latex)
                print('done!')  if not silently else None


        home_dir = os.path.expanduser("~")
        print(f"Saved at: {'~'+folder.replace(home_dir, '')}") if not silently else None
        
    def to_excel(self, *args, **kws):
        """
        Save tibble to excel.

        Details
        -------
        See polars `write_excel()` for details.
        
        Returns
        -------
        None
        """
        writer = self.to_polars().write_excel
        kws_reader = _filter_kwargs_for(writer, kws)

        silently = kws.get("silently", False)
        ext = kws['ext']
        fn = f"{kws['fn']}.{ext}"
        fn_base = os.path.basename(fn)

        print(f'Saving {fn_base}...', end='') if not silently else None
        kws_reader['workbook'] = fn
        writer(*args, **kws_reader)
        print('done!')  if not silently else None

    def to_csv(self, *args, **kws):
        """
        Save tibble to csv.

        Details
        -------
        See polars `write_csv()` for details.
        
        Returns
        -------
        None
        """
        writer = self.to_polars().write_csv
        kws_reader = _filter_kwargs_for(writer, kws)

        silently = kws.get("silently", False)
        ext = kws['ext']
        fn = f"{kws['fn']}.{ext}"
        fn_base = os.path.basename(fn)

        print(f'Saving {fn_base}...', end='') if not silently else None
        kws_reader['file'] = fn
        kws_reader.setdefault('separator', _csv_sep_for(ext, kws.get('sep', None)))
        writer(*args, **kws_reader)
        print('done!')  if not silently else None

    def to_latex(self,
                 fn = None,
                 header = None,
                 digits = 4,
                 caption = None,
                 label = None,
                 align = None,
                 na_rep  =  '',
                 position = '!htb',
                 group_rows_by = None,
                 group_title_align = 'l',
                 footnotes = None,
                 footnotes_width = None, #'\\linewidth',
                 index = False,
                 escape = False,
                 longtable = False,
                 longtable_singlespace = True,
                 rotate = False,
                 scale = True,
                 parse_linebreaks=True,
                 tabular = False,
                 stamp = "",
                 stamp_features = None,
                 *args, **kws
                 ):
        """
        Convert the object to a LaTeX tabular representation.

        Parameters
        ----------
        fn : str
            Path with filename

        header : list of tuples, optional
            The column headers for the LaTeX table. Each tuple corresponds to a column.
            Ex: This will create upper level header with grouped columns

                [("", "col 1"),
                 ("Group A", "col 2"),
                 ("Group A", "col 3"),
                 ("Group B", "col 4")
                 ("Group B", "col 5"),
                ]
            This will create two upper level header with grouped columns

                [("Group 1", ""       , "col 1"),
                 ("Group 1", "Group A", "col 2"),
                 ("Group 1", "Group A", "col 3"),
                 (""       , "Group B", "col 4")
                 (""       , "Group B", "col 5"),
                 ]
        digits : int, default=4
            Number of decimal places to round the numerical values in the table.

        caption : str, optional
            The caption for the LaTeX table.

        label : str, optional
            The label for referencing the table in LaTeX.

        align : str, optional
            Column alignment specifications (e.g., 'lcr').

        na_rep : str, default=''
            The representation for NaN values in the table.

        position : str, default='!htbp'
            The placement option for the table in the LaTeX document.

        footnotes : dict, optional
            A dictionary where keys are column alignments ('c', 'r', or 'l')
            and values are the respective footnote strings.

        footnotes_width : str, None
            Width of the footnote. Example: '\\linewidth', '40pt'
            If None, impose no restriction to the width

        group_rows_by : str, default=None
            Name of the variable in the data with values to group
            the rows by. For ordered factors, groups follow the declared levels.

        group_title_align : str, default='l'
            Alignment of the title of each row group

        index : bool, default=False
            Whether to include the index in the LaTeX table.

        escape : bool or list of str, default=False
            Whether to escape LaTeX special characters. If True, escape
            all special characters (&, %, $, #, _, {, }, ~, ^, \\).
            If a list of strings, escape only those characters in the
            cell values and column headers. Ex: escape=['%'] escapes
            only the percent sign.

        longtable : bool, deafult=False
            If True, table spans multiple pages

        longtable_singlespace : bool
            Force single space to longtables

        rotate : bool
            Whether to use landscape table

        scale : bool, default=True
            If True, scales the table to fit the linewidth when
            the table exceeds that size
            Note: ignored when longtable=True. This is a LaTeX
                  limitation because longtable does not use
                  tabular.

        parse_linebreaks : book, default=True
            If True, parse \\n and replace it with \\makecel
            to produce linebreaks

        tabular : bool, default=False
            Whether to use a tabular format for the output.

        stamp : str, default=""
            Text stamped diagonally across the table, like a watermark.
            Ex: stamp="Placeholder\\n(simulated data)". Use \\n to
            break lines. LaTeX markup is allowed, and the text is not
            escaped. If empty (default), no stamp is added.
            The stamp is centered automatically, horizontally on the
            table and vertically between its top and bottom rules, for
            any table size, including scaled and rotated tables. In a
            multipage table (longtable=True) each page gets its own
            stamp, centered on the part of the table on that page.
            No custom LaTeX command or .sty file is needed. The table
            code is self-contained and requires only the LaTeX
            packages graphicx and xcolor.
            Note: with longtable=True the position of the stamp is
                  read from the .aux file, so the document must be
                  compiled twice (longtable itself already requires
                  that), or three times when column widths change.

        stamp_features : dict, optional
            Appearance of the stamp. The position is always computed
            automatically. Missing keys use the default values.

                color : str, default='red!25!white'
                    Color, in xcolor syntax
                size : str or number, default='Huge'
                    A LaTeX font size command ('tiny', 'scriptsize',
                    'footnotesize', 'small', 'normalsize', 'large',
                    'Large', 'LARGE', 'huge', 'Huge') or a font size
                    in points (it requires a scalable font)
                angle : number, default=45
                    Rotation in degrees, counterclockwise
                bold : bool, default=True
                    Whether to use bold font
                align : str, default='c'
                    Alignment of the lines of a stamp with more than
                    one line ('l', 'c', or 'r')
                fit : bool, default=True
                    If True, the stamp is shrunk when it is larger
                    than the table, so it never covers the caption
                    or the surrounding text. It is never enlarged.
                layer : str, default='back'
                    'back' prints the stamp behind the content of
                    the table, which remains readable. 'front'
                    prints it over the content.

            Ex: stamp_features={'color': 'gray!40', 'angle': 30}

        Returns
        -------
            str
                A LaTeX formatted string of the tibble.
        """
        NEW_LINE_MARKER = '__new_lines__'

        stamp = str(stamp).strip() if stamp is not None else ""
        if stamp:
            stamp_features = self.__to_latex_stamp_features__(stamp_features)

        assert footnotes is None or isinstance(footnotes, dict),\
            "'footnote' must be a dictionary"

        # escape LaTeX characters here, not in pandas, so the new line
        # marker below is not escaped
        escape_chars = None
        if escape is True:
            escape = list(_LATEX_ESCAPES)
        elif isinstance(escape, str):
            escape = [escape]
        if isinstance(escape, (list, tuple, set)):
            escape_chars = list(escape)
            unknown = [c for c in escape_chars if c not in _LATEX_ESCAPES]
            assert not unknown, (f"Cannot escape {unknown}. Valid characters: "
                                 f"{list(_LATEX_ESCAPES)}")
            escape = False

        # remove \n in the table cels .... (see below)
        # cast categorical/enum to string first, str.replace_all only works on strings
        cat_cols = [c for c, dtype in self.to_polars().schema.items()
                    if dtype == pl.Categorical or isinstance(dtype, pl.Enum)]
        factor_groups = group_rows_by in cat_cols
        if factor_groups:
            # Sort while the grouping column still carries its factor order.
            self = self.arrange(group_rows_by)
        if cat_cols:
            self = self.mutate(across(cat_cols, lambda col: col.cast(pl.String)))
        char_cols = self.to_polars().select(cs.string()).columns
        if char_cols and escape_chars:
            self = self.mutate(across(char_cols, lambda col: col.map_elements(
                lambda v: _latex_escape(v, escape_chars), return_dtype=pl.String)))
        if char_cols:
            self = self.mutate(across(char_cols, lambda col: str_replace_all(col, '\n', NEW_LINE_MARKER)))

        if group_rows_by is not None:
            if not factor_groups:
                self = self.arrange(group_rows_by)
            tabm = self.to_pandas().drop([group_rows_by], axis=1)
        else:
            tabm = self.to_pandas()
        ncols = tabm.shape[1]

        if tabular and not longtable:
            position=None

        if align is None:
            align = 'l'*ncols

        if header is not None:
            tabm.columns = pd.MultiIndex.from_tuples(header)

        if escape_chars:
            if isinstance(tabm.columns, pd.MultiIndex):
                tabm.columns = pd.MultiIndex.from_tuples(
                    [tuple(_latex_escape(str(c), escape_chars) for c in col)
                     for col in tabm.columns])
            else:
                tabm.columns = [_latex_escape(str(c), escape_chars) for c in tabm.columns]
            
        tabl = (tabm
                # .round(digits)
                # .astype(str)
                .to_latex(index = index,
                          escape = escape,
                          caption = caption,
                          label = label,
                          sparsify = True,
                          multirow = True,
                          multicolumn = True,
                          multicolumn_format = 'c',
                          column_format = align,
                          bold_rows = True,
                          na_rep = na_rep,
                          float_format=f"%.{digits}f",
                          position = position
                          ))

        rows = tabl.splitlines()
        # put \n back .... (see above)
        rows = [r.replace(NEW_LINE_MARKER, '\n') for r in rows]

        if group_rows_by is not None:
            rows = self.__to_latex_group_rows__(group_rows_by, group_title_align, ncols, rows)

        # add centering
        row = [i for i, txt in enumerate(rows) if
               bool(re.search(pattern='begin.*tabular', string=txt))][0]
        rows.insert(row,f"\\centering")

        footnotes_formated = ""
        if footnotes is not None:
            for align_note, footnote in footnotes.items():
                footnote = [footnote] if isinstance(footnote, str) else footnote
                for fni in footnote:
                    if footnotes_width is None:
                        notes = f"\\multicolumn{{{ncols}}}{{{align_note}}}{{{fni}}}\\\\"
                    else:
                        # notes = (f"\\multicolumn{{{ncols}}}{{{align_note}}}{{\\begin{{minipage}}[t]"+
                        #          f"{{{footnotes_width}}}{fni}\\end{{minipage}}}}\\\\")
                        notes = (f"\\multicolumn{{{ncols}}}{{@{{}}p{{\\dimexpr {footnotes_width}\\relax}}@{{}}}}"+
                                 f"{{\\footnotesize {fni}}}\\\\")

                    footnotes_formated += notes
                    if not longtable:
                        row = [idx for idx, s in enumerate(rows) if 'bottomrule' in s ][0]
                        rows.insert(row + 1, notes)


        # rejoin table
        tabl = "\n".join(rows)

        # add midrules
        if header is not None:
            tabl = self.__to_latex_add_midrules_to_table__(tabl)

        if longtable:
            tabl = self.__to_latex_multipage__(tabl, caption, ncols, align,
                                               label, position,
                                               footnotes_formated,
                                               longtable_singlespace)

        if rotate:
            tabl = re.sub(pattern="^", repl='\\\\begin{landscape}', string=tabl)
            tabl = re.sub(pattern="$", repl='\\\\end{landscape}', string=tabl)

        # (a stamped table is scaled by the code that adds the stamp)
        if scale and not longtable and not stamp:
            box = '\\resizebox{\\ifdim\\width>\\linewidth\\linewidth\\else\\width\\fi}{!}{'
            tabl = tabl.replace('\\begin{tabular}', f"{box}\n\\begin{{tabular}}")
            tabl = tabl.replace('\\end{tabular}', "\\end{tabular}}")

        # linebreaks:
        if parse_linebreaks:
            tabl = self.__to_latex_breaklines__(tabl, longtable)

        # stamp (must come last, it relies on the final rows of the table)
        if stamp:
            stamp_box = self.__to_latex_stamp_box__(stamp, stamp_features)
            if longtable:
                tabl = self.__to_latex_stamp_longtable__(tabl, stamp_box, stamp_features, ncols)
            else:
                tabl = self.__to_latex_stamp_table__(tabl, stamp_box, stamp_features, align, scale)

        # the comments that mark the body of a longtable were only
        # needed above; the final code has no comment character
        if longtable:
            tabl = re.sub(r'[ \t]*% -+ BODY (?:begins|ends) -+[ \t]*\n?', '', tabl)

        if fn:
            with open(fn, 'w') as f:
                f.write(tabl)
            tabl = None

        return tabl

    def to_dta(self, *args, **kws):
        """
        Save tibble to dta.

        Details
        -------
        See polars `write_dta()` for details.
        
        Returns
        -------
        None
        """
        writer = self.to_pandas().to_stata
        kws_reader = _filter_kwargs_for(writer, kws)

        silently = kws.get("silently", False)
        ext = kws['ext']
        fn = f"{kws['fn']}.{ext}"
        fn_base = os.path.basename(fn)

        print(f'Saving {fn_base}...', end='') if not silently else None
        kws_reader['path'] = fn
        kws_reader.setdefault('write_index', False)
        writer(*args, **kws_reader)
        print('done!')  if not silently else None

    def to_parquet(self,
                      file = str,
                      compression = 'snappy',
                      use_pyarrow = False,
                      silently=False, 
                      *args,
                      **kws):
        """Write a data frame to a parquet"""
        writer = super().write_parquet
        kws_reader = _filter_kwargs_for(writer, kws)

        ext = kws['ext']
        fn = f"{kws['fn']}.{ext}"
        fn_base = os.path.basename(fn)

        print(f'Saving {fn_base}...', end='') if not silently else None
        writer(file=fn, compression = compression, use_pyarrow = use_pyarrow, *args, **kws_reader)
        print('done!')  if not silently else None

    # Reporting (to_latex)
    # ---------
    def __to_latex_process_header_line_for_cmid__(self, line: str) -> str:
        # Given a header line (without the trailing newline),
        # parse for multicolumn commands and generate a line of cmidrule(s)
        # based on the non-empty group labels.

        # Example:
        #   Input line: r"\\multicolumn{3}{c}{Combine} & \\multicolumn{3}{c}{} \\"
        #   Output: r"\\cmidrule(lr){1-3} \\"

        # Remove trailing "\\" if present
        line_clean = line.strip()
        if line_clean.endswith(r'\\'):
            line_clean = line_clean[:-2].strip()

        # Split the row into cells (assuming & is the column separator)
        cells = [cell.strip() for cell in line_clean.split('&')]
        col_counter = 0
        midrules = []

        # Regex to capture multicolumn: number of columns and content.
        # This assumes a simple structure without nested braces.
        multicolumn_pattern = re.compile(r'\\multicolumn\{(\d+)\}\{[^}]*\}\{([^}]*)\}')

        for cell in cells:
            m = multicolumn_pattern.search(cell)
            if m:
                span = int(m.group(1))
                content = m.group(2).strip()
                start = col_counter + 1
                end = col_counter + span
                # Only add a midrule if the cell’s content is not empty
                if content:
                    midrules.append(r'\cmidrule(lr){' + f"{start}-{end}" + '}')
                col_counter += span
            else:
                # A normal cell occupies one column.
                col_counter += 1

        if midrules:
            # Join the midrule commands (separated by a space) and add the trailing \\.
            return " ".join(midrules) #+ r' \\'
        else:
            return ""

    def __to_latex_add_midrules_to_table__(self, latex_table: str) -> str:
        # Given a LaTeX table (as a string) that uses booktabs commands,
        # insert automatically generated cmidrule lines for header rows that
        # contain multicolumn cells.

        # Assumes that the header is contained between the \\toprule and the first \\midrule.
        lines = latex_table.splitlines()
        new_lines = []
        in_header = False
        header_lines = []  # temporarily hold header lines

        for line in lines:
            # When we hit \toprule, we start the header section.
            if r'\toprule' in line:
                in_header = True
                new_lines.append(line)
            # When we hit the first \midrule, process any stored header rows.
            elif in_header and r'\midrule' in line:
                # Process each header line: output the line and, if applicable, a cmidrule line.
                for hline in header_lines:
                    new_lines.append(hline)
                    cmid_line = self.__to_latex_process_header_line_for_cmid__(hline)
                    if cmid_line:
                        new_lines.append(cmid_line)
                # Now add the \midrule line and stop header processing.
                new_lines.append(line)
                in_header = False
                header_lines = []
            elif in_header:
                # Collect header rows (these are the lines between \toprule and \midrule).
                header_lines.append(line)
            else:
                # Outside the header section, just pass the line along.
                new_lines.append(line)

        return "\n".join(new_lines)

    def __to_latex_multipage__(self, tabl, caption, ncols, align,
                               label, position, footnote,
                               longtable_singlespace):
        header_old = self.__to_latex_extract_header__(tabl)

        # The caption is printed once on the first page, with the label,
        # and repeated on the following pages without a new entry in the
        # list of tables. Without a caption, the label is kept in a
        # \noalign so it does not create an empty row.
        has_caption = caption is not None and str(caption).strip() != ''
        caption_first = caption_next = ''
        if has_caption:
            caption_first = f"\\caption{{{caption}}}"
            if label:
                caption_first += f"\\label{{{label}}}"
            caption_first += "\\\\\n"
            caption_next = f"\\caption[]{{{caption}}}\\\\"
        elif label:
            caption_first = f"\\noalign{{\\label{{{label}}}}}\n"

        header_new = f"""
          {header_old}

        \\endfirsthead
          {caption_next}
         \\multicolumn{{{ncols}}}{{l}}{{\\textit{{(continued)}}}}\\\\
        \\toprule
          {header_old}
        \\midrule
        \\endhead

        \\bottomrule
        {footnote}
        \\multicolumn{{{ncols}}}{{r@{{}}}}{{\\textit{{(continued \\ldots)}}}}\\\\
        \\endfoot
        {footnote}
        \\endlastfoot
        % ----------------- BODY begins -----------------
        """

        longtable_begin = f'\\begin{{longtable}}{{{align}}}\n{caption_first}'
        longtable_end   = f'% ----------------- BODY ends -----------------\n\\end{{longtable}}'
        if longtable_singlespace:
            longtable_begin = '\\begin{spacing}{1}\n' + longtable_begin 
            longtable_end   =  longtable_end + "\n\\end{spacing}"

        # header: only the rows right after the top rule, never a row
        # of the body that happens to have the same content
        top = tabl.find('\\toprule')
        start = tabl.find(header_old, top) if header_old and top != -1 else -1
        if start != -1:
            tabl = tabl[:start] + header_new + tabl[start + len(header_old):]

        # beginning: everything from \begin{table} to \begin{tabular}
        # (caption, label, and \centering) is replaced; the table
        # environment may be absent (position=None)
        begin = re.compile(r'(?:\\begin\{table\}.*?)?(?:\\centering\s*)?\\begin\{tabular\}\{'
                           + re.escape(align) + r'\}[ \t]*\n?', flags=re.DOTALL)
        tabl = begin.sub(lambda m: longtable_begin, tabl, count=1)

        # end
        stop = tabl.rfind('\\end{tabular}')
        if stop != -1:
            rest = re.sub(r'^\\end\{tabular\}\s*(?:\\end\{table\})?', '', tabl[stop:])
            tabl = tabl[:stop] + longtable_end + rest
        return tabl
    
    def __to_latex_extract_header__(self, latex_table: str) -> str:
        # Extract the header section from a LaTeX table.

        # The header is defined as the text between the first occurrence of
        # '\\toprule' and '\\midrule'. This function returns that section
        # as a single string.

        # Parameters:
        #   latex_table (str): The complete LaTeX table as a string.

        # Returns:
        #   str: The header lines between '\\toprule' and '\\midrule', with
        #        surrounding whitespace removed.

        # Use re.DOTALL so that '.' matches newline characters.
        pattern = re.compile(r'\\toprule\s*(.*?)\s*\\midrule', re.DOTALL)
        match = pattern.search(latex_table)
        if match:
            return match.group(1).strip()
        else:
            return ""

    def __to_latex_group_rows__(self, group_rows_by, group_title_align, ncols, rows):

        position_first_row = self.__to_latex_group_rows_starting_positions__(rows)
        position_last_row = self.__to_latex_group_rows_ending_positions__(rows, position_first_row)

        # get groups locations
        groups = (self
                  .pull(group_rows_by)
                  .to_list())
        groups_row_locations = {groups[0]: 0}
        for i in range(1, len(groups)):
            if groups[i] != groups[i-1]:
                groups_row_locations[groups[i]] = i

        # insert horizontal space on grouped rows
        for i in range(position_first_row, position_last_row):
            rows[i] = '\\hspace{1em}' + rows[i] 

        # insert groups heading rows
        # print(f"First row position: {position_first_row}" )
        # print(groups_row_locations)
        # [print(f"{i+1} {r}") for i, r in enumerate(rows)]
        for key, pos in sorted(groups_row_locations.items(),
                               key=lambda item: item[1], reverse=True):
            group_title = f"\\addlinespace[0.3em]\\multicolumn{{{ncols}}}{{{group_title_align}}}{{ \\textbf{{{key}}} }}\\\\"
            rows.insert(position_first_row + pos, group_title )

        return rows

    def __to_latex_group_rows_starting_positions__(self, rows):
        # Given a list of LaTeX table rows, returns the index of the first row
        # containing '\\midrule' after the last occurrence of a row containing '\\toprule'.
        # If either token is not found, the function returns None.

        last_top_index = -1
        res = None

        # Iterate over rows to find the last index containing '\toprule'
        for i, row in enumerate(rows):
            if r'\toprule' in row:
                last_top_index = i

        if last_top_index == -1:
            res = None

        # Search for the first occurrence of '\midrule' after the last '\toprule'
        for i in range(last_top_index + 1, len(rows)):
            if r'\midrule' in rows[i]:
                res = i+1  # Return the index of the row containing '\midrule'

        return res

    def __to_latex_group_rows_ending_positions__(self, rows, position_first_row):
        last_table_row_index = -1
        for i, row in enumerate(rows[position_first_row:]):
            if r'\bottomrule' in row:
                last_table_row_index = position_first_row + i
                break

        return last_table_row_index 

    def __to_latex_breaklines__(self, table_str, longtable=False):
        # Given a LaTeX table string containing a tabular environment,
        # replace internal newline characters within table cells (i.e. those
        # that occur within the cell content, not the row terminators) by 
        # LaTeX line breaks and wrap the cell text with \makecell{...}.

        # Table rules such as \\toprule, \midrule, and \\bottomrule are left untouched.

        # Parameters:
        #     table_str (str): A string containing a LaTeX table.

        # Returns:
        #     str: The modified LaTeX table string.

        def process_tabular(match):
            # match.group(1): The \begin{tabular}{...} line
            # match.group(2): The content inside the tabular environment
            # match.group(3): The \end{tabular} line
            begin_tabular = match.group(1)
            content = match.group(2)
            end_tabular = match.group(3)

            # Split the content into parts while preserving the row separator.
            # We assume each row ends with a double backslash (\\) followed by optional whitespace and a newline.
            parts = re.split(r'(\\\\\s*\n|\\toprule\n|\\midrule\n|\\bottomrule\n)', content)

            # Reassemble rows as tuples: (row_text, row_separator)
            rows = []
            for i in range(0, len(parts), 2):
                row_text = parts[i]
                separator = parts[i+1] if i+1 < len(parts) else ''
                rows.append((row_text, separator))

            processed_rows = []
            for row_text, row_sep in rows:
                # Skip processing for rows that are table rules.
                if row_text.strip() in ('\\toprule', '\\midrule', '\\bottomrule') or\
                   bool(re.search(pattern="cmidrule", string=row_text)):
                    processed_rows.append(row_text + row_sep)
                    continue

                # Split the row into cells using the ampersand (&) as the delimiter
                # (escaped ampersands, \&, are part of the cell content).
                cells = re.split(r'(?<!\\)&', row_text)
                new_cells = []
                for cell in cells:
                    # Remove only trailing whitespace from the cell.
                    cell_clean = cell.rstrip()
                    # Check if the cell contains an internal newline.
                    if '\n' in cell_clean:
                        # Remove any extra whitespace from the beginning and end.
                        cell_core = cell_clean.strip()
                        # Split the cell content by newline, strip each line, and join with LaTeX's line-break command.
                        cell_lines = cell_core.split('\n')
                        cell_with_breaks = r'\\'.join(line.strip() for line in cell_lines)
                        # Wrap the content with \makecell{...}
                        cell_processed = r'\makecell{' + cell_with_breaks + '}'
                    else:
                        cell_processed = cell
                    new_cells.append(cell_processed)
                # Reassemble the row from its cells and append the preserved row separator.
                new_row = " & ".join(new_cells)
                processed_rows.append(new_row + row_sep)

            # Reassemble the entire tabular content.
            new_content = "".join(processed_rows)
            return begin_tabular + new_content + end_tabular

        # Process only the tabular environment in the table string.
        if not longtable:
            regex = r'(\\begin\{tabular\}\{[^}]*\})(.*?)(\\end\{tabular\})'
        else:
            regex = r'(. ----------------- BODY begins -----------------)(.*?)(. ----------------- BODY ends -----------------)'
        new_table_str = re.sub(
            regex,
            process_tabular,
            table_str,
            flags=re.DOTALL
        )
        return new_table_str

    def __to_latex_stamp_features__(self, stamp_features):
        # Validate the features of the stamp and complete them with the defaults.
        if stamp_features is None:
            stamp_features = {}
        if not isinstance(stamp_features, dict):
            raise TypeError("'stamp_features' must be a dictionary")
        unknown = [k for k in stamp_features if k not in _LATEX_STAMP_FEATURES]
        if unknown:
            raise ValueError(f"Unknown stamp feature(s) {unknown}. "
                             f"Valid features: {list(_LATEX_STAMP_FEATURES)}")
        feats = {**_LATEX_STAMP_FEATURES, **stamp_features}

        def is_number(x):
            return isinstance(x, (int, float)) and not isinstance(x, bool)

        if not isinstance(feats['color'], str) or not feats['color'].strip():
            raise ValueError("Stamp 'color' must be a color in xcolor syntax, "
                             "e.g. 'red!25!white'")
        size = feats['size']
        if isinstance(size, str):
            size = size.strip().lstrip('\\')
            if size not in _LATEX_FONT_SIZES:
                raise ValueError(f"Stamp 'size' must be one of {list(_LATEX_FONT_SIZES)} "
                                 "or a font size in points")
            feats['size'] = size
        elif not (is_number(size) and size > 0):
            raise ValueError(f"Stamp 'size' must be one of {list(_LATEX_FONT_SIZES)} "
                             "or a font size in points")
        if not is_number(feats['angle']):
            raise ValueError("Stamp 'angle' must be a number (degrees)")
        if feats['align'] not in ('l', 'c', 'r'):
            raise ValueError("Stamp 'align' must be 'l', 'c', or 'r'")
        if feats['layer'] not in ('back', 'front'):
            raise ValueError("Stamp 'layer' must be 'back' or 'front'")
        for key in ('bold', 'fit'):
            if not isinstance(feats[key], bool):
                raise ValueError(f"Stamp '{key}' must be True or False")
        return feats

    def __to_latex_stamp_box__(self, stamp, feats):
        # LaTeX code of the stamp itself: rotated, colored text. The
        # lines go in a one-column tabular, so the box is as wide as
        # the longest line and rotates around its true center.
        lines = [line.strip() for line in stamp.split('\n')]
        text = '\\\\'.join(lines)
        size = feats['size']
        if isinstance(size, str):
            font = f"\\{size}"
        else:
            font = f"\\fontsize{{{size:g}}}{{{1.2 * size:g}}}\\selectfont"
        if feats['bold']:
            font += "\\bfseries"
        return (f"\\rotatebox[origin=c]{{{feats['angle']:g}}}{{"
                f"\\textcolor{{{feats['color'].strip()}}}{{{font}"
                f"\\renewcommand{{\\arraystretch}}{{1}}"
                f"\\begin{{tabular}}{{@{{}}{feats['align']}@{{}}}}{text}\\end{{tabular}}}}}}")

    def __to_latex_stamp_fit__(self, width, height):
        # LaTeX code that shrinks the stamp (box 6) to the given width
        # and height when it is larger than them, keeping its proportions.
        return (f"\\ifdim\\wd6>{width} \\sbox6{{\\resizebox{{{width}}}{{!}}{{\\usebox6}}}}\\fi\n"
                f"\\ifdim\\dimexpr\\ht6+\\dp6\\relax>{height} "
                f"\\sbox6{{\\resizebox*{{!}}{{{height}}}{{\\usebox6}}}}\\fi\n")

    def __to_latex_stamp_table__(self, tabl, stamp_box, feats, align, scale):
        # Stamp of a table that fits in one page. The tabular is saved
        # in a box and measured by LaTeX itself, and the stamp is
        # printed centered on that box: horizontally on the table,
        # vertically between the top and bottom rules (footnotes are
        # below the bottom rule, so their height is measured apart
        # and discounted). Nothing depends on the size of the table.
        begin, end = '\\begin{tabular}', '\\end{tabular}'
        start = tabl.find(begin)
        stop = tabl.rfind(end)
        if start == -1 or stop == -1:
            return tabl
        tabular = tabl[start:stop + len(end)]

        # (no "%" in this code; see _LATEX_STAMP_LONGTABLE)
        code = ["\\begingroup",
                "\\sbox4{" + tabular + "}\\relax",
                "\\dimen4=0pt\\relax"]

        # height of the footnotes
        rule = tabular.rfind('\\bottomrule')
        notes = tabular[rule + len('\\bottomrule'):-len(end)].strip() if rule != -1 else ''
        if notes:
            code += [f"\\sbox6{{\\begin{{tabular}}{{{align}}}",
                     notes,
                     "\\end{tabular}}\\relax",
                     "\\dimen4=\\dimexpr\\ht6+\\dp6\\relax"]

        # scale the table down if it is wider than the line
        if scale:
            code += ["\\ifdim\\wd4>\\linewidth",
                     "\\dimen4=\\dimexpr\\dimen4*\\numexpr\\linewidth\\relax/\\numexpr\\wd4\\relax\\relax",
                     "\\sbox4{\\resizebox{\\linewidth}{!}{\\usebox4}}\\relax",
                     "\\fi"]

        code += [f"\\sbox6{{{stamp_box}}}\\relax"]
        if feats['fit']:
            code += ["\\dimen6=\\dimexpr\\ht4+\\dp4-\\dimen4\\relax",
                     self.__to_latex_stamp_fit__('\\wd4', '\\dimen6').rstrip('\n')]

        overlay = "\\makebox[\\wd4][c]{\\raisebox{\\dimen6}[0pt][0pt]{\\usebox6}}"
        if feats['layer'] == 'back':
            printed = f"\\leavevmode\\makebox[0pt][l]{{{overlay}}}\\usebox4"
        else:
            printed = f"\\leavevmode\\usebox4\\makebox[0pt][r]{{{overlay}}}"
        code += ["\\dimen6=\\dimexpr(\\ht4-\\dp4+\\dimen4-\\ht6+\\dp6)/2\\relax",
                 printed + "\\endgroup"]

        return tabl[:start] + "\n".join(code) + tabl[stop + len(end):]

    def __to_latex_stamp_longtable__(self, tabl, stamp_box, feats, ncols):
        # Stamp of a multipage table. See _LATEX_STAMP_LONGTABLE.
        body_begins = '% ----------------- BODY begins -----------------'
        body_ends = '% ----------------- BODY ends -----------------'
        if body_begins not in tabl or body_ends not in tabl:
            return tabl

        # the id keeps the positions of different tables apart in the .aux file
        uid = "tpstamp@" + hashlib.md5((tabl + stamp_box).encode()).hexdigest()[:8]

        # every row of the body saves its position (one of them draws the stamp)
        head, rest = tabl.split(body_begins, 1)
        body, tail = rest.rsplit(body_ends, 1)
        rows = body.split('\n')
        n = 0
        for i, row in enumerate(rows):
            if row.rstrip().endswith('\\\\'):
                n += 1
                rows[i] = row.rstrip() + f"\\noalign{{\\tpstampanchor{{{n}}}}}"
        tabl = head + body_begins + '\n'.join(rows) + body_ends + tail

        # top and bottom rules save their position on every page; a row
        # with no height, in the first header, saves the left and right
        # limits of the table
        page = "\\the\\value{page}"
        edges = (f"\\multicolumn{{{ncols}}}{{@{{}}l@{{}}}}"
                 "{\\tpstamprec{L}\\hfill\\tpstamprec{R}}"
                 "\\\\*[-\\dimexpr\\ht\\csname @arstrutbox\\endcsname"
                 "+\\dp\\csname @arstrutbox\\endcsname\\relax]\n")
        top = f"\\noalign{{\\tpstamprec{{T@{page}}}}}\\toprule"
        tabl = tabl.replace('\\bottomrule', f"\\bottomrule\\noalign{{\\tpstamprec{{B@{page}}}}}")
        tabl = tabl.replace('\\toprule', top)
        tabl = tabl.replace(top, edges + top, 1)

        # definitions
        fit = self.__to_latex_stamp_fit__('\\dimen4', '\\dimen6') if feats['fit'] else ''
        defs = (_LATEX_STAMP_LONGTABLE
                .replace('<NEIGHBOR>', '-1' if feats['layer'] == 'back' else '+1')
                .replace('<FIT>', fit)
                .replace('<STAMP>', stamp_box)
                .replace('<ID>', uid))
        return tabl.replace('\\begin{longtable}', defs + '\\begin{longtable}', 1)

    # convert 
    # -------
    def to_dict(self, *, as_series = True):
        """
        Aggregate data with summary statistics

        Parameters
        ----------
        as_series : bool
            If True - returns the dict values as Series
            If False - returns the dict values as lists

        Examples
        --------
        >>> df.to_dict()
        >>> df.to_dict(as_series = False)
        """
        return super().to_dict(as_series = as_series)

    def to_pandas(self):
        """
        Convert to a pandas DataFrame

        Examples
        --------
        >>> df.to_pandas()
        """
        # keep order of factors (pl.Enum)
        enum_columns = [col for col in self.names if self.pull(col).dtype == pl.Enum]
        res = self.to_polars().to_pandas()
        if enum_columns :
            for col in enum_columns:
                # Get unique categories in order of appearance
                categories_in_order = self.pull(col).cat.get_categories().to_list()
                # Convert the column to Categorical
                res[col] = pd.Categorical(
                    res[col],
                    categories=categories_in_order,
                    ordered=True
                )
        return res

    def to_polars(self):
        """
        Convert to a polars DataFrame

        Examples
        --------
        >>> df.to_polars()
        """
        self = copy.copy(self)
        self.__class__ = pl.DataFrame
        return self

class _NestedSummary():
    # Display placeholder for a nested table inside a printed tibble
    def __init__(self, df):
        # tibbles block 'shape'; read it through polars so it also works for
        # tibbles whose class comes from another import of the package
        # (e.g., objects created before the module was reloaded)
        if isinstance(df, pl.DataFrame):
            self.shape = pl.DataFrame.__getattribute__(df, 'shape')
        else:
            self.shape = df.shape

    def __repr__(self):
        return f"[{self.shape[0]}x{self.shape[1]}]"

    __str__ = __repr__

class TibbleGroupBy(pl.dataframe.group_by.GroupBy):

    def __init__(self, df, by, *args, **kwargs):
        assert isinstance(by, str) or isinstance(by, list), "Use list or string to group by."
        if "predicates" in inspect.signature(pl.dataframe.group_by.GroupBy.__init__).parameters:
            kwargs.setdefault("predicates", None)
        super().__init__(df, by, *args, **kwargs)
        self.df = df
        self.by = by if isinstance(by, list) else [by]

    @property
    def _constructor(self):
        return TibbleGroupBy

    def mutate(self, *args, **kwargs):
        return self.df.mutate(*args, by=self.by, **kwargs)

    def filter(self, *args, **kwargs):
        out = self.map_groups(lambda x: from_polars(x).filter(*args, **kwargs))
        return out

    def summarize(self, *args, **kwargs):
        out = self.map_groups(lambda x: from_polars(x).summarise(by=self.by, *args, **kwargs))
        return out

    def summarise(self, *args, **kwargs):
        out = self.map_groups(lambda x: from_polars(x).summarise(by=self.by, *args, **kwargs))
        return out

def from_polars(df):
    """
    Convert from polars DataFrame to tibble

    Parameters
    ----------
    df : DataFrame
        pl.DataFrame to convert to a tibble

    Returns
    -------
    tibble

    Examples
    --------
    >>> tp.from_polars(df)
    """
    # df = copy.copy(df)
    # df.__class__ = tibble
    df = tibble(df)
    return df

def from_pandas(df):
    """
    Convert from pandas DataFrame to tibble

    Parameters
    ----------
    df : DataFrame
        pd.DataFrame to convert to a tibble

    Returns
    -------
    tibble

    Examples
    --------
    >>> tp.from_pandas(df)
    """
    if isinstance(df, pd.DataFrame):
        names_pandas = list(df.columns)

        # First: detect problematic columns
        problematic_columns = []
        for column in df.columns:
            try:
                # Try converting this single column via Polars
                _ = pl.from_pandas(df[[column]])
            except Exception as col_error:
                print(f"Note: Column '{column}' caused an error: {col_error}")
                problematic_columns.append(column)

        # Second: coerce only problematic columns to string
        if problematic_columns:
            print("Converting problematic columns to string:", problematic_columns)
            for column in problematic_columns:
                df[column] = df[column].astype("string")

        # Finally: convert the (possibly adjusted) DataFrame once
        try:
            df = from_polars(pl.from_pandas(df))
        except Exception as e:
            # Last-resort fallback: convert everything to string
            print(f"Error during full-frame conversion even after fixes: {e}")
            print("Falling back to converting all columns to string.")
            df = from_polars(pl.from_pandas(df.astype("string")))

        # polars may rename string column names during the conversion
        # (e.g., '' becomes 'column_0', depending on the version);
        # restore the original names
        new_names = [old if isinstance(old, str) else new
                     for old, new in zip(names_pandas, df.names)]
        if new_names != df.names and len(set(new_names)) == len(new_names):
            pdf = df.to_polars()
            pdf.columns = new_names
            df = from_polars(pdf)

    elif isinstance(df, tibble):
        # already a tibble, nothing to do
        pass
    elif isinstance(df, pl.DataFrame):
        # convert directly from Polars tibble
        df = from_polars(df)
    else:
        df = None

    return df
    
_allowed_methods = [
    'dtypes', 'frame_equal',
    'get_columns', 'lazy', 'pipe',
    'iter_rows'
    ]

_polars_methods = [
    'apply',
    'columns',
    'describe',
    'downsample',
    'drop_duplicates',
    'explode',
    'fill_nan',
    'fill_null',
    'find_idx_by_name',
    'fold',
    'get_column',
    'groupby',
    'hash_rows',
    'height',
    'hstack',
    'insert_at_idx',
    'interpolate',
    'is_duplicated',
    'is_unique',
    'join',
    'limit',
    'max',
    'mean',
    'median',
    'melt',
    'min',
    'n_chunks',
    'null_count',
    'quantile',
    'rechunk',
    # 'replace',
    'replace_at_idx',
    'row',
    'rows'
    'sample',
    'select_at_idx',
    'shape',
    'shift',
    'shift_and_fill',
    'shrink_to_fit',
    'sort',
    'std',
    'sum',
    # 'to_arrow',
    # 'to_dict',
    'to_dicts',
    'to_dummies',
    'to_ipc',
    'to_json',
    'to_numpy'
    'to_pandas'
    'to_parquet',
    'transpose',
    # 'unnest',
    'unique',
    'var',
    'width',
    'with_column',
    'with_columns',
    'with_column_renamed',
    'with_columns'
    ]

def __get_accepted_output_formats__(_print=False):
    ACCEPTED_FILES = {
        'csv-like'                : ['csv', 'CSV', 'tsv','TSV', 'dat', 'DAT', 'txt', 'TXT'],
        'excel-like'              : ['xls', 'xlsx', 'xlt', 'XLT', 'xltx', 'XLTX',
                                     'ods', 'ODS', 'XLS', 'XLSX'],
        'latex'                   : ['tex', 'TEX'],
        'Stata files'             : ['dta', 'DTA'],
        'parquet'                 : ['parquet', 'PARQUET']
    }
    if _print:
        res = None
        for file_types, extensions in ACCEPTED_FILES.items():
            exts = sorted(set([s.lower().replace(".", '') for s in extensions]))
            print(f"- {file_types}: {', '.join(exts)}")
    else:
        res = ACCEPTED_FILES
    return res
