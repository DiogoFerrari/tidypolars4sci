import tidypolars4sci as tp
from tidypolars4sci import col
import polars as pl
import polars.selectors as cs
import math
import pytest

def test_abs():
    """Can get absolute value"""
    df = tp.tibble(x = range(-3, 0))
    actual = df.mutate(abs_x = tp.abs('x'), abs_col_x = tp.abs(col('x')))
    expected = tp.tibble(x = range(-3, 0), abs_x = range(3, 0, -1), abs_col_x = range(3, 0, -1))
    assert actual.equals(expected), "abs failed"

def test_agg_stats():
    """Can get aggregation statistics"""
    df = tp.tibble(x = range(3), y = [2, 1, 0])
    actual = (
        df
        .summarize(
            corr = tp.cor('x', 'y'),
            count_x = tp.count('x'), count_col_x = tp.count(col('x')),
            cov = tp.cov('x', 'y'),
            first_x = tp.first('x'), first_col_x = tp.first(col('x')),
            last_x = tp.last('x'), last_col_x = tp.last(col('x')),
            max_x = tp.max('x'), max_col_x = tp.max(col('x')),
            mean_x = tp.mean('x'), mean_col_x = tp.mean(col('x')),
            median_x = tp.median('x'), median_col_x = tp.median(col('x')),
            min_x = tp.min('x'), min_col_x = tp.min(col('x')),
            n = tp.n(),
            n_distinct_x = tp.n_distinct('x'), n_distinct_col_x = tp.n_distinct(col('x')),
            quantile_x = tp.quantile('x', .25),
            sd_x = tp.sd('x'), sd_col_x = tp.sd(col('x')),
            sum_x = tp.sum('x'), sum_col_x = tp.sum(col('x')),
            var_y = tp.var('y')
        )
        .mutate(tp.as_integer(cs.numeric().as_expr()))
    )
    expected = tp.tibble(
        corr = [-1],
        count_x = [3], count_col_x = [3],
        cov = [-1],
        first_x = [0], first_col_x = [0],
        last_x = [2], last_col_x = [2],
        max_x = [2], max_col_x = [2],
        mean_x = [1], mean_col_x = [1],
        median_x = [1], median_col_x = [1],
        min_x = [0], min_col_x = [0],
        n = [3],
        n_distinct_x = [3], n_distinct_col_x = [3],
        quantile_x = [1],
        sd_x = [1], sd_col_x = [1],
        sum_x = [3], sum_col_x = [3],
        var_y = [1]
    )
    assert actual.equals(expected), "aggregation stats failed"

def test_case_when():
    """Can use case_when"""
    df = tp.tibble(x = range(1, 4))
    actual = df.mutate(case_x = tp.case_when(col('x') < 2).then(0)
                                .when(col('x') < 3).then(1)
                                .otherwise(0))
    expected = tp.tibble(x = range(1, 4), case_x = [0, 1, 0])
    assert actual.equals(expected), "case_when failed"

def test_case_when_pairs_with_string_literals():
    df = tp.tibble(x=[1, 2, 3])
    actual = df.mutate(y=tp.case_when(col('x') == 1, 'one', col('x') == 2, 'two', _default='other'))
    assert actual.pull('y').to_list() == ['one', 'two', 'other']

def test_casting():
    """Can do type casting"""
    df = tp.tibble(int_col = [0, 0, 1], float_col = [1.0, 2.0, 3.0], chr_col = ["1", "2", "3"])
    actual = (
        df
        .mutate(float_cast = tp.as_float('int_col'),
                int_cast = tp.as_integer('float_col'),
                string_cast = tp.as_string('int_col'),
                bool_cast = tp.as_boolean('int_col'))
        .select('float_cast', 'int_cast', 'string_cast', 'bool_cast')
    )
    expected = tp.tibble(float_cast = [0.0, 0.0, 1.0],
                         int_cast = [1, 2, 3],
                         string_cast = ["0", "0", "1"],
                         bool_cast = [False, False, True])
    assert actual.equals(expected), "casting failed"

def test_coalesce():
    """Can use coalesce"""
    df = tp.tibble(x = [None, None, 1], y = [2, None, 2], z = [3, 3, 3])
    actual = (
        df
        .mutate(
            coalesce_x = tp.coalesce(col('x'), col('y'), col('z'))
        )
        .select('coalesce_x')
    )
    expected = tp.tibble(coalesce_x = [2, 3, 1])
    assert actual.equals(expected), "coalesce failed"

def test_floor():
    """Can get the floor"""
    df = tp.tibble(x = [1.1, 5.5])
    actual = df.mutate(floor_x = tp.floor('x')).select('floor_x')
    expected = tp.tibble(floor_x = [1.0, 5.0])
    assert actual.equals(expected), "floor failed"

def test_lag():
    """Can get lagging values with function"""
    df = tp.tibble({'x': range(3)})
    actual = df.mutate(lag_null = tp.lag(col('x')),
                       lag_default = tp.lag('x', default = 1))
    expected = tp.tibble({'x': range(3),
                          'lag_null': [None, 0, 1],
                          'lag_default': [1, 0, 1]})
    assert actual.equals(expected, null_equal = True), "lag failed"

def test_lead():
    """Can get leading values with function"""
    df = tp.tibble({'x': range(3)})
    actual = df.mutate(lead_null = tp.lead(col('x')),
                       lead_default = tp.lead('x', default = 1))
    expected = tp.tibble({'x': range(3),
                          'lead_null': [1, 2, None],
                          'lead_default': [1, 2, 1]})
    assert actual.equals(expected, null_equal = True), "lead failed"

def test_logs():
    """Can get leading values with function"""
    df = tp.tibble({'x': range(1, 4)})
    actual = df.mutate(log = tp.log(col('x')).round(2),
                       log10 = tp.log10('x').round(2))
    expected = df.mutate(log = col('x').log().round(2), log10 = col('x').log10().round(2))
    assert actual.equals(expected), "log failed"

def test_if_else():
    """Can use if_else"""
    df = tp.tibble(x = range(1, 4))
    actual = df.mutate(case_x = tp.if_else(col('x') < 2, 1, 0))
    expected = tp.tibble(x = range(1, 4), case_x = [1, 0, 0])
    assert actual.equals(expected), "if_else failed"

def test_map():
    """Can use row-wise map without explicitly setting output dtype"""
    def stars(pvalue):
        return '***' if pvalue < 0.01 else ('*' if pvalue < 0.05 else '')

    df = tp.tibble({'a': [1, 10, 100], 'b': [2, -20, 100], 'pvalue': [0.001, 0.02, 0.2]})
    actual = df.mutate(
        min_ab = tp.map(['a', 'b'], lambda a, b: min(a, b)),
        sig = tp.map(['pvalue'], stars)
    )
    expected = tp.tibble({
        'a': [1, 10, 100],
        'b': [2, -20, 100],
        'pvalue': [0.001, 0.02, 0.2],
        'min_ab': [1, -20, 100],
        'sig': ['***', '*', '']
    })
    assert actual.equals(expected), "map dtype resolution failed"

def test_map_explicit_object_dtype():
    """An explicit pl.Object return dtype is kept"""
    df = tp.tibble({'x': [1, 2, 3]})
    actual = df.mutate(y = tp.map(['x'], lambda x: x + 1, return_dtype = pl.Object))
    assert actual.to_polars()['y'].dtype == pl.Object
    assert actual.to_polars()['y'].to_list() == [2, 3, 4]

def test_map_return_dtype():
    """Can set a return dtype for row-wise map"""
    df = tp.tibble({'x': [1, 2, 3]})
    actual = df.mutate(x_chr = tp.map(['x'], lambda x: str(x), return_dtype = pl.String))
    expected = tp.tibble({'x': [1, 2, 3], 'x_chr': ["1", "2", "3"]})
    assert actual.equals(expected), "map return_dtype failed"

def test_is_predicates():
    """Can use is predicates"""
    df = tp.tibble(x = [0.0, 1.0, 2.0],
                   y = [None, math.inf, math.nan])
    actual = (
        df
        .mutate(
            between = tp.between('x', 1, 2),
            is_finite = tp.is_finite('x'),
            is_in = tp.is_in('x', [1.0, 2.0]),
            is_infinite = tp.is_infinite('y'),
            is_not = tp.is_not(tp.is_finite(col('x'))),
            is_not_in = tp.is_not_in('x', [1.0, 2.0]),
            is_not_null = tp.is_not_null('y'),
            is_null = tp.is_null('y')

        )
    ).drop(['x', 'y'])
    expected = tp.tibble(
        between = [False, True, True],
        is_finite = [True, True, True],
        is_in = [False, True, True],
        is_infinite = [None, True, False],
        is_not = [False, False, False],
        is_not_in = [True, False, False],
        is_not_null = [False, True, True],
        is_null = [True, False, False]
    )
    assert actual.equals(expected, null_equal = True), "is_predicates failed"

def test_rep():
    df = tp.tibble(x = [0, 1], y = [0, 1])
    assert tp.rep(df, 2).equals(df.bind_rows(df)), "rep df failed"
    assert tp.rep(1, 2).equals(tp.Series([1, 1])), "rep int failed"
    assert tp.rep("a", 2).equals(tp.Series(["a", "a"])), "rep str failed"
    assert tp.rep(True, 2).equals(tp.Series([True, True])), "rep bool failed"
    assert tp.rep(tp.Series([0, 1]), 2).equals(tp.Series([0, 1, 0, 1])), "rep series failed"

def test_replace_null():
    """Can replace nulls"""
    df = tp.tibble(x = [0, None], y = [None, None])
    actual = df.mutate(x = tp.replace_null(col('x'), 1))
    expected = tp.tibble(x = [0, 1], y = [None, None])
    assert actual.equals(expected), "replace_null function failed"

def test_null_helpers_accept_column_names():
    df = tp.tibble(x=[1, None, None], y=[None, 2, None])
    actual = df.mutate(z=tp.coalesce('x', 'y'), filled=tp.replace_null('z', 0))
    assert actual.pull('filled').to_list() == [1, 2, 0]

def test_row_number():
    """Can get row number"""
    df = tp.tibble(x = ['a', 'a', 'b'])
    actual = df.mutate(row_num = tp.row_number())
    expected = tp.tibble(x = ['a', 'a', 'b'], row_num = [1, 2, 3])
    assert actual.equals(expected), "row_number failed"

def test_row_number_group():
    """Can get row number by group"""
    df = tp.tibble(x = ['a', 'a', 'b'])
    actual = (
        df.mutate(group_row_num = tp.row_number(), by = 'x')
        .arrange('x', 'group_row_num')
    )
    expected = tp.tibble(x = ['a', 'a', 'b'], group_row_num = [1, 1, 2])
    assert actual.equals(expected), "group row_number failed"

def test_round():
    """Can round values"""
    df = tp.tibble(x = [1.11, 2.22, 3.33])
    actual = df.mutate(x = tp.round(col('x'), 1))
    expected = tp.tibble(x = [1.1, 2.2, 3.3])
    assert actual.equals(expected), "round failed"

def test_sqrt():
    """Can get the square root"""
    df = tp.tibble(x = [9, 25, 100])
    actual = df.mutate(x = tp.sqrt('x'))
    expected = tp.tibble(x = [3, 5, 10])
    assert actual.equals(expected), "sqrt failed"


def test_map_nested_objects():
    """Nested tibbles and model objects can be passed between map calls."""
    class Fit:
        def __init__(self, formula, data):
            self.formula = formula
            self.nobs = data.to_polars().height

    df = tp.tibble(pid=[1, 1, 2], policy_group=['a', 'a', 'b'], Y=[1, 2, 3])
    actual = df.nest(['pid', 'policy_group']).mutate(
        formula="Y ~ treat",
        fit=tp.map(['formula', 'data'], Fit),
        nobs=tp.map(['fit'], lambda fit: fit.nobs),
        formula_up=tp.map(['formula'], lambda formula: formula.upper()),
        data2=tp.map(['data'], lambda data: data),
    )
    out = actual.to_polars()
    assert out['fit'].dtype == pl.Object
    assert out['data2'].dtype == pl.Object
    assert out['nobs'].dtype == pl.Int64
    assert out['formula_up'].dtype == pl.String
    assert out['nobs'].to_list() == [2, 1]
    assert [fit.formula for fit in actual.to_polars()['fit']] == ['Y ~ treat', 'Y ~ treat']


def test_map_object_inputs_none_result():
    """A callback returning None must not panic on nested input columns."""
    df = tp.tibble(pid=[1, 2], Y=[1, 2]).nest('pid')
    actual = df.mutate(
        formula="Y ~ treat",
        fit=tp.map(['formula', 'data'], lambda formula, data: None),
    )
    assert actual.to_polars()['fit'].to_list() == [None, None]


def test_map_infer_dtype():
    df = tp.tibble(x=[1, 2, 3])
    actual = df.mutate(y=tp.map(['x'], lambda x: x + 1, return_dtype=None))
    assert actual.to_polars()['y'].dtype == pl.Int64
    assert actual.to_polars()['y'].to_list() == [2, 3, 4]


def test_map_resolves_dtype_with_by():
    """Resolved dtypes also work for grouped mutate"""
    df = tp.tibble(g=['a', 'a', 'b'], x=[1.5, 2.5, 3.5])
    actual = df.mutate(y=tp.map(['x'], lambda x: x * 2), by='g')
    assert actual.to_polars()['y'].dtype == pl.Float64
    assert sorted(actual.to_polars()['y'].to_list()) == [3.0, 5.0, 7.0]

def test_map_unpacks_multiple_args():
    """The function always receives one positional argument per column"""
    def add(a, b):
        return a + b

    df = tp.tibble({'a': [1, 2, 3], 'b': [10, 20, 30]})
    actual = df.mutate(
        s1 = tp.map(['a', 'b'], lambda a, b: a + b),
        s2 = tp.map(['a', 'b'], add),
        s3 = tp.map(['a', 'b'], lambda *row: row[0] + row[1]),
        s4 = tp.map(['a', 'b'], tp.func(add)),
        s5 = tp.map(['a', 'b'], lambda *args: sum(args)),
    )
    for col in ['s1', 's2', 's3', 's4', 's5']:
        assert actual.pull(col).to_list() == [11, 22, 33], col

def test_map_single_column_receives_value():
    """With one column the function receives the value, not a list"""
    df = tp.tibble({'x': [1, 2, 3]})
    actual = df.mutate(
        is_list = tp.map(['x'], lambda x: isinstance(x, list)),
        y = tp.map('x', lambda x: x + 1),
    )
    assert actual.pull('is_list').to_list() == [False, False, False]
    assert actual.pull('y').to_list() == [2, 3, 4]

def test_map_wrong_arity_raises():
    """A function that does not accept one argument per column fails"""
    df = tp.tibble({'a': [1, 2], 'b': [3, 4]})
    with pytest.raises(TypeError):
        df.mutate(s = tp.map(['a', 'b'], lambda row: row[0] + row[1]))

def test_map_in_explicit_grouped_mutate():
    df = tp.tibble(g=['a', 'b', 'a'], x=[1, 4, 3])
    actual = df.group_by('g').mutate(centered=tp.map([col('x') - col('x').mean()], lambda x: x))
    assert actual.arrange('x').pull('centered').to_list() == [-1.0, 1.0, 0.0]

def test_map_unpacks_nested():
    """Can map over nested data with multiple arguments"""
    df = tp.tibble({'g': ['a', 'a', 'b'], 'x': [1, 2, 3]})
    actual = (df
              .nest('g')
              .mutate(data = tp.map(['data', 'g'], lambda d, g: d.mutate(g2 = g)))
              .unnest('data')
              .arrange('x'))
    assert actual.pull('g2').to_list() == ['a', 'a', 'b']

def test_map_parallel_matches_serial():
    """parallel=True gives the same results and dtypes as the default"""
    def add(a, b):
        return a + b

    df = tp.tibble({'g': ['a', 'a', 'b', 'b'], 'a': [1, 2, 3, 4], 'b': [10, 20, 30, 40]})
    kwargs = dict(
        s1 = lambda p: tp.map(['a', 'b'], lambda a, b: a + b, parallel=p, n_jobs=2),
        s2 = lambda p: tp.map(['a', 'b'], add, parallel=p, n_jobs=2),
        s3 = lambda p: tp.map('a', lambda a: str(a), parallel=p, n_jobs=2),
    )
    serial = df.mutate(**{k: f(False) for k, f in kwargs.items()})
    parallel = df.mutate(**{k: f(True) for k, f in kwargs.items()})
    assert parallel.equals(serial)
    assert parallel.to_polars()['s1'].dtype == pl.Int64
    assert parallel.to_polars()['s3'].dtype == pl.String

def test_map_parallel_with_by():
    """parallel=True works in grouped mutate"""
    def add(a, b):
        return a + b

    df = tp.tibble({'g': ['a', 'a', 'b', 'b'], 'a': [1, 2, 3, 4], 'b': [10, 20, 30, 40]})
    grouped = df.mutate(s = tp.map(['a', 'b'], add, parallel=True, n_jobs=2), by='g')
    assert grouped.arrange('a').pull('s').to_list() == [11, 22, 33, 44]

def test_map_parallel_nested():
    """parallel=True works with nested tibbles as input and output"""
    df = tp.tibble({'g': ['a', 'a', 'b'], 'x': [1, 2, 3]})
    actual = (df
              .nest('g')
              .mutate(n = tp.map('data', lambda d: d.nrow, parallel=True, n_jobs=2),
                      data = tp.map(['data', 'g'], lambda d, g: d.mutate(g2 = g),
                                    parallel=True, n_jobs=2)))
    assert actual.arrange('g').pull('n').to_list() == [2, 1]
    assert actual.unnest('data').arrange('x').pull('g2').to_list() == ['a', 'a', 'b']

def test_map_parallel_empty():
    """parallel=True works with no rows"""
    df = tp.tibble({'x': [1]}).filter(col('x') > 1)
    actual = df.mutate(y = tp.map('x', lambda x: x + 1, parallel=True, n_jobs=2))
    assert actual.nrow == 0

def test_map_parallel_n_jobs():
    """By default, parallel map uses all cores but two (at least one)"""
    from joblib import cpu_count
    from tidypolars4sci.funs import _map_n_jobs
    assert _map_n_jobs(None) == max(1, cpu_count() - 2)
    assert _map_n_jobs(3) == 3
    for bad in [0, -1, 2.5, True, 'all']:
        with pytest.raises(ValueError):
            _map_n_jobs(bad)
    with pytest.raises(ValueError):
        tp.map('x', lambda x: x, parallel=True, n_jobs=0)
