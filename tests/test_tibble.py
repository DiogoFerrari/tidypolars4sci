import tidypolars4sci as tp
from tidypolars4sci import col
import inspect
import pandas as pd
import polars as pl
import pytest
import shutil
import subprocess
from tidypolars4sci.utils import _repeat

def test_arrange1():
    """Can arrange ascending"""
    df = tp.tibble(x = ['a', 'a', 'b'], y = [2, 1, 3])
    actual = df.arrange('y')
    expected = tp.tibble(x = ['a', 'a', 'b'], y = [1, 2, 3])
    assert actual.equals(expected), "arrange ascending failed"
    assert type(actual) == tp.tibble, "arrange didn't return a tibble"

def test_arrange2():
    """Can arrange descending"""
    df = tp.tibble({'x': ['a', 'a', 'b'], 'y': [2, 1, 3]})
    actual = df.arrange(tp.desc('x'), 'y')
    expected = tp.tibble({'x': ['b', 'a', 'a'], 'y': [3, 1, 2]})
    assert actual.equals(expected), "arrange descending failed"

def test_arrange_across():
    """Can arrange across"""
    df = tp.tibble({'x': ['a', 'a', 'b'], 'y': [1, 2, 3], 'z': [1, 2, 3]})
    actual = df.arrange(
        tp.across(['x']),
        tp.across(['y', 'z'], tp.desc)
    )
    expected = tp.tibble(x = ['a', 'a', 'b'], y = [2, 1, 3], z = [2, 1, 3])
    assert actual.equals(expected), "arrange across failed"

def test_bind_cols_single():
    """Can bind_cols"""
    df1 = tp.tibble({'x': ['a', 'a', 'b'], 'y': [1, 2, 3]})
    df2 = tp.tibble({'z': [4, 4, 4]})
    actual = df1.bind_cols(df2)
    expected = tp.tibble({'x': ['a', 'a', 'b'], 'y': [1, 2, 3], 'z':[4, 4, 4]})
    assert actual.equals(expected), "bind_cols failed"
    assert type(actual) == tp.tibble, "bind_cols didn't return a tibble"

def test_bind_cols_multiple():
    """Can bind_cols multiple"""
    df1 = tp.tibble(x = range(3))
    df2 = tp.tibble(y = range(3))
    df3 = tp.tibble(z = range(3))
    actual = df1.bind_cols(df2, df3)
    expected = tp.tibble(x = range(3), y = range(3), z = range(3))
    assert actual.equals(expected), "multiple bind_cols failed"

def test_bind_rows_single():
    """Can bind rows"""
    df1 = tp.tibble({'x': ['a', 'a'], 'y': [2, 1]})
    df2 = tp.tibble({'x': ['b'], 'y': [3]})
    actual = df1.bind_rows(df2)
    expected = tp.tibble({'x': ['a', 'a', 'b'], 'y': [2, 1, 3]})
    assert actual.equals(expected), "bind_rows failed"
    assert type(actual) == tp.tibble, "bind_rows didn't return a tibble"

def test_bind_rows_auto_align():
    """Can bind rows"""
    df1 = tp.tibble(x = ['a', 'a'], y = [2, 1])
    df2 = tp.tibble(y = [3], x = ['b'])
    actual = df1.bind_rows(df2)
    expected = tp.tibble({'x': ['a', 'a', 'b'], 'y': [2, 1, 3]})
    assert actual.equals(expected), "bind_rows auto-align failed"

def test_bind_rows_multiple():
    """Can bind rows (multiple)"""
    df1 = tp.tibble({'x': ['a', 'a'], 'y': [2, 1]})
    df2 = tp.tibble({'x': ['b'], 'y': [3]})
    df3 = tp.tibble({'x': ['b'], 'y': [3]})
    actual = df1.bind_rows(df2, df3)
    expected = tp.tibble({'x': ['a', 'a', 'b', 'b'], 'y': [2, 1, 3, 3]})
    assert actual.equals(expected), "bind_rows multiple failed"

def test_clone():
    df = tp.tibble(x = range(3), y = range(3))
    actual = df.clone()
    assert type(actual) == tp.tibble, "clone didn't return a tibble"

def test_count_no_args():
    """Can count rows (no args)"""
    df = tp.tibble({'x': ['a', 'a', 'b'], 'y': [1, 1, 1]})
    actual = df.count()
    expected = tp.tibble({'n': [3]})
    assert actual.equals(expected), "count with no args failed"

def test_count_one_arg():
    """Can count rows (one arg)"""
    df = tp.tibble({'x': ['a', 'a', 'b'], 'y': [1, 1, 1]})
    actual = df.count('x', sort = True)
    expected = tp.tibble({'x': ['a', 'b'], 'n': [2, 1]})
    assert actual.equals(expected), "count with one arg failed"

def test_crossing_dict():
    """Can cross values in a dict, keeping list elements"""
    d = {'d1': [2, 3], 'd2': [['a'], ['x', 'z']]}
    actual = tp.tibble().crossing(d)
    expected = tp.tibble({'d1': [2, 2, 3, 3],
                          'd2': [['a'], ['x', 'z'], ['a'], ['x', 'z']]})
    assert actual.equals(expected), "crossing with dict failed"

def test_crossing_dict_flatten():
    """Can cross values in a dict, flattening list elements"""
    d = {'d1': [2, 3], 'd2': [['a'], ['x', 'z']]}
    actual = tp.tibble().crossing(d, flatten_dict=True)
    expected = tp.tibble({'d1': [2, 2, 2, 3, 3, 3],
                          'd2': ['a', 'x', 'z', 'a', 'x', 'z']})
    assert actual.equals(expected), "crossing with flatten_dict failed"

def test_crossing_dict_and_kwargs():
    """Can cross existing rows with a dict and kwargs"""
    df = tp.tibble({'a': [1, 2]})
    actual = df.crossing({'d': ['x', 'y']}, e = [0, 1])
    expected = tp.tibble({'a': [1, 1, 1, 1, 2, 2, 2, 2],
                          'd': ['x', 'x', 'y', 'y'] * 2,
                          'e': [0, 1] * 4})
    assert actual.equals(expected), "crossing with dict and kwargs failed"

def test_crossing_long():
    """Can cross in long format, with key and values columns"""
    df = tp.tibble({'a': [1, 2]})
    actual = df.crossing({'d': ['x', 'y']}, e = ['u'], format='long')
    expected = tp.tibble({'a': [1, 1, 1, 2, 2, 2],
                          'key': ['d', 'd', 'e'] * 2,
                          'values': ['x', 'y', 'u'] * 2})
    assert actual.equals(expected), "crossing with format='long' failed"

def test_crossing_long_flatten_and_mixed_types():
    """Long format flattens nested lists and casts mixed types to str"""
    d = {'d1': [2, 3], 'd2': [['a'], ['x', 'z']]}
    actual = tp.tibble().crossing(d, flatten_dict=True, format='long')
    expected = tp.tibble({'key': ['d1', 'd1', 'd2', 'd2', 'd2'],
                          'values': ['2', '3', 'a', 'x', 'z']})
    assert actual.equals(expected), "crossing long with flatten_dict failed"

def test_crossing_long_keeps_nested_lists():
    """Long format keeps nested lists when flatten_dict=False"""
    d = {'d1': [2, 3], 'd2': [['a'], ['x', 'z']]}
    actual = tp.tibble().crossing(d, format='long')
    expected = tp.tibble({'key': ['d1', 'd1', 'd2', 'd2'],
                          'values': [['2'], ['3'], ['a'], ['x', 'z']]})
    assert actual.equals(expected), "crossing long with nested lists failed"

def test_crossing_long_colnames():
    """Can set the column names of the long format"""
    actual = tp.tibble().crossing(c=['x', 'y'], format='long',
                                  long_colnames=['variable', 'value'])
    expected = tp.tibble({'variable': ['c', 'c'], 'value': ['x', 'y']})
    assert actual.equals(expected), "crossing with long_colnames failed"

def test_crossing_long_avoids_name_conflict():
    """Long format adds a numeric suffix when key/values already exist"""
    df = tp.tibble({'key': [1], 'key1': [2]})
    actual = df.crossing(c=['x'], format='long')
    assert actual.names == ['key', 'key1', 'key2', 'values2']
    df = tp.tibble({'values': [1]})
    actual = df.crossing(c=['x'], format='long',
                         long_colnames=('key', 'values'))
    assert actual.names == ['values', 'key1', 'values1']

def test_crossing_invalid_format():
    """Invalid format or long_colnames raise ValueError"""
    with pytest.raises(ValueError):
        tp.tibble().crossing(c=[1], format='tall')
    with pytest.raises(ValueError):
        tp.tibble().crossing(c=[1], format='long', long_colnames=['a'])

def test_distinct_empty():
    """Can distinct columns"""
    df = tp.tibble({'x': ['a', 'a', 'b'], 'y': ['a', 'a', 'b']})
    actual = df.distinct().arrange('x', 'y')
    expected = tp.tibble({'x': ['a', 'b'], 'y': ['a', 'b']})
    assert actual.equals(expected), "empty distinct failed"
    assert type(actual) == tp.tibble, "distinct didn't return a tibble"

def test_distinct_select():
    """Can distinct on selected columns while keeping all columns by default"""
    df = tp.tibble({'x': ['a', 'a', 'b'], 'y': [2, 1, 3]})
    actual = df.distinct('x').arrange('x')
    assert actual.names == ['x', 'y'], "distinct dropped columns with keep_all=True"
    assert actual.nrow == 2, "distinct kept duplicated rows"
    assert actual.pull('x').to_list() == ['a', 'b'], "distinct with select failed"
    assert actual.pull('y')[0] in (1, 2), "distinct kept a y value not paired with x == 'a'"
    assert actual.pull('y')[1] == 3, "distinct kept a y value not paired with x == 'b'"

def test_drop():
    """Can drop columns"""
    df = tp.tibble(x = range(3), y = range(3))
    actual = df.drop('x')
    expected = tp.tibble(y = range(3))
    assert actual.equals(expected), "drop failed"
    assert type(actual) == tp.tibble, "drop didn't return a tibble"

def test_drop_null_empty():
    """Can drop nulls from all cols"""
    df = tp.tibble(x = [1, None, 3], y = [None, 2, 3], z = range(1, 4))
    actual = df.drop_null()
    expected = tp.tibble(x = [3], y = [3], z = [3])
    assert actual.equals(expected), "empty drop_null failed"
    assert type(actual) == tp.tibble, "drop_null didn't return a tibble"

def test_drop_null_select():
    """Can drop nulls with selection"""
    df = tp.tibble(x = [1, None, 3], y = [None, 2, 3], z = range(1, 4))
    actual = df.drop_null('x')
    expected = tp.tibble(x = [1, 3], y = [None, 3], z = [1, 3])
    assert actual.equals(expected, null_equal = True), "drop_null with selection failed"

def test_fill():
    """Can fill"""
    df = tp.tibble({'chr': ['a', None], 'int': [1, None]})
    actual = df.fill('chr', 'int')
    expected = tp.tibble({'chr': ['a', 'a'], 'int': [1, 1]})
    assert actual.equals(expected), "fill failed"
    assert type(actual) == tp.tibble, "fill didn't return a tibble"


def test_fill_down_uses_value_from_row_above():
    df = tp.tibble(x=[1, None, None, 2, None])

    actual = df.fill("x", direction="down")
    expected = tp.tibble(x=[1, 1, 1, 2, 2])

    assert actual.equals(expected)


def test_fill_can_treat_empty_strings_as_null():
    df = tp.tibble(x=["first", "", "  ", None, "next", ""])

    assert df.fill("x").equals(
        tp.tibble(x=["first", "", "  ", "  ", "next", ""])
    )
    assert df.fill("x", include_empty_str=True).equals(
        tp.tibble(x=["first", "first", "first", "first", "next", "next"])
    )


def test_fill_accepts_values_to_treat_as_null_by_column():
    df = tp.tibble(
        status=["open", "missing", "closed"],
        score=[1, None, 3],
    )

    actual = df.fill("score", {"status": "missing"})
    expected = tp.tibble(status=["open", "open", "closed"], score=[1, 1, 3])

    assert actual.equals(expected)

def test_filter():
    """Can filter multiple conditions"""
    df = tp.tibble({'x': range(10), 'y': range(10)})
    actual = df.filter(col('x') <= 3, col('y') < 2)
    expected = tp.tibble({'x': range(2), 'y': range(2)})
    assert actual.equals(expected), "filter failed"
    assert type(actual) == tp.tibble, "filter didn't return a tibble"

def test_filter_grouped():
    df = tp.tibble(x = range(3), y = ['a', 'a', 'b'])
    actual = df.filter(col('x') <= col('x').mean(), by = 'y').arrange('y')
    expected = tp.tibble(x = [0, 2], y = ['a', 'b'])
    assert actual.equals(expected), "grouped filter failed"
    assert type(actual) == tp.tibble, "grouped filter didn't return a tibble"

def test_full_join():
    """Can perform a full join"""
    df1 = tp.tibble(x = ['a', 'a', 'b'], y = range(3))
    df2 = tp.tibble(x = ['a'], z = range(1))
    actual = df1.full_join(df2)
    expected = tp.tibble(x = ['a', 'a', 'b'], y = [0, 1, 2], z = [0, 0, None])
    assert actual.equals(expected, null_equal = True), "full_join failed"
    assert type(actual) == tp.tibble, "full_join didn't return a tibble"

def test_inner_join():
    """Can perform a inner join"""
    df1 = tp.tibble(x = ['a', 'a', 'b'], y = range(3))
    df2 = tp.tibble(x = ['a'], z = range(1))
    actual = df1.inner_join(df2)
    expected = tp.tibble(x = ['a', 'a'], y = [0, 1], z = [0, 0])
    assert actual.equals(expected), "inner_join failed"
    assert type(actual) == tp.tibble, "inner_join didn't return a tibble"

def test_left_join():
    """Can perform a left join"""
    df1 = tp.tibble(x = ['a', 'a', 'b'], y = range(3))
    df2 = tp.tibble(x = ['a', 'b'], z = range(2))
    actual = df1.left_join(df2)
    expected = tp.tibble(x = ['a', 'a', 'b'], y = range(3), z = [0, 0 ,1])
    assert actual.equals(expected), "left_join failed"
    assert type(actual) == tp.tibble, "left_join didn't return a tibble"

def test_mutate():
    """Can edit existing columns and can add columns"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    actual = df.mutate(double_x = col('x') * 2,
                       y = col('y') + 10,
                       y_plus_3 = col('y') + 3)
    expected = tp.tibble(
        x = _repeat(1, 3),
        y = _repeat(12, 3),
        double_x = _repeat(2, 3),
        y_plus_3 = _repeat(15, 3)
    )
    assert actual.equals(expected), "mutate failed"
    assert type(actual) == tp.tibble, "mutate didn't return a tibble"

def test_mutate_across():
    """Can mutate multiple columns simultaneously"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    actual = df.mutate(tp.across(tp.Int64, lambda x: x * 2),
                       x_plus_y = col('x') + col('y'))
    expected = tp.tibble(
        {'x': _repeat(2, 3),
         'y': _repeat(4, 3),
         'x_plus_y': _repeat(6, 3)}
    )
    assert actual.equals(expected), "mutate across failed"

def test_mutate_constant():
    """Can add a constant value without tp.lit"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    actual = df.mutate(z = "z")
    expected = tp.tibble(
        x = _repeat(1, 3),
        y = _repeat(2, 3),
        z = _repeat('z', 3)
    )
    assert actual.equals(expected), "mutate failed"

def test_names():
    """Can get column names"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    assert df.names == ['x', 'y'], "names failed"

def test_ncol():
    """Can number of columns"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    assert df.ncol == 2, "ncol failed"

def test_nrow():
    """Can number of rows"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    assert df.nrow == 3, "nrow failed"

def test_pivot_longer1():
    "Can pivot all (unspecified) cols to long"
    df = tp.tibble({'x': [1, 2], 'y': [3, 4]})
    actual = df.pivot_longer()
    expected = tp.tibble({'name': ['x', 'x', 'y', 'y'], 'value': range(1, 5)})
    assert actual.equals(expected), "unspecified pivot_longer failed"
    assert type(actual) == tp.tibble, "pivot_longer didn't return a tibble"

def test_pivot_longer2():
    """Can pivot all (specified) cols to long"""
    df = tp.tibble({'x': [1, 2], 'y': [3, 4]})
    actual = df.pivot_longer(['x', 'y'])
    expected = tp.tibble({'name': ['x', 'x', 'y', 'y'], 'value': range(1, 5)})
    assert actual.equals(expected), "specified pivot_longer failed"

def test_pivot_wider1():
    """Can pivot all cols to wide"""
    df = tp.tibble({'label': ['x', 'y', 'z'], 'val': range(1, 4)})
    actual = df.pivot_wider(names_from = 'label', values_from = 'val').select('x', 'y', 'z')
    expected = tp.tibble({'x': [1], 'y': [2], 'z': [3]})
    assert actual.equals(expected), "pivot_wider all cols failed"
    assert type(actual) == tp.tibble, "pivot_wider didn't return a tibble"

def test_pivot_wider2():
    """Can pivot cols to wide with id col"""
    df = tp.tibble({'id': _repeat(1, 3), 'label': ['x', 'y', 'z'], 'val': range(1, 4)})
    actual = df.pivot_wider(names_from = 'label', values_from = 'val').select('id', 'x', 'y', 'z')
    expected = tp.tibble({'id': [1], 'x': [1], 'y': [2], 'z': [3]})
    assert actual.equals(expected), "pivot_wider with id failed"

def test_pivot_wider3():
    """Can pivot cols to wide with values filled"""
    df = tp.tibble({'id': _repeat(1, 3), 'label': ['x', 'y', 'z'], 'val': range(1, 4)})
    actual = (
        df.pivot_wider(names_from = 'label', values_from = 'id', values_fill = 0)
        .select('val', 'x', 'y', 'z').arrange('val')
    )
    expected = tp.tibble({'val': [1, 2, 3], 'x': [1, 0, 0], 'y': [0, 1, 0], 'z': [0, 0, 1]})
    assert actual.equals(expected), "pivot_wider with values filled failed"

def test_pivot_wider4():
    """Can pivot cols to wide with values filled - doesn't affect id col"""
    df = tp.tibble(id = [None, 2], var = ["x", "y"], val = [1, 2])
    actual = (
        df.pivot_wider(names_from = "var", values_from = "val", values_fill = 0)
        .select('id', 'x', 'y')
        .arrange('y')
    )
    expected = tp.tibble({'id': [None, 2], 'x': [1, 0], 'y': [0, 2]})
    assert actual.equals(expected), "pivot_wider with values filled failed"

def test_print():
    """Printing doesn't alter class of df"""
    df = tp.tibble(x = range(3), y = range(3))
    repr(df)
    print(df)
    assert isinstance(df, tp.tibble), "Printing failed"

def test_pull():
    """Can use pull"""
    df = tp.tibble({'x': _repeat(1, 3), 'y': _repeat(2, 3)})
    actual = df.pull('x')
    expected = df.to_polars().get_column('x')
    assert actual.equals(expected), "pull failed"

def test_pull_dict():
    """Can use pull_dict"""
    df = tp.tibble({'k': ['a', 'b', 'c'], 'v': [1, 2, 3]})
    actual = df.pull_dict('k', 'v')
    assert actual == {'a': 1, 'b': 2, 'c': 3}, "pull_dict failed"
    assert df.pull_dict('v', 'k') == {1: 'a', 2: 'b', 3: 'c'}, "pull_dict reversed failed"
    with pytest.raises(ValueError):
        df.pull_dict('k', 'missing')
    with pytest.raises(ValueError):
        df.pull_dict(['k', 'missing'], 'v')
    with pytest.raises(TypeError):
        df.pull_dict(1, 'v')
    with pytest.raises(TypeError):
        df.pull_dict([], 'v')
    with pytest.raises(TypeError):
        df.pull_dict('k', 'v', sep=1)

def test_pull_dict_with_lists():
    """pull_dict accepts lists of columns for key and value"""
    df = tp.tibble({'k1': ['a', 'b'], 'k2': [1, 2], 'v1': [10, 20], 'v2': ['x', 'y']})

    # list key: joined with sep (default ' - '), or tuple when sep is None
    assert df.pull_dict(['k1', 'k2'], 'v1') == {'a - 1': 10, 'b - 2': 20}
    assert df.pull_dict(['k1', 'k2'], 'v1', sep='_') == {'a_1': 10, 'b_2': 20}
    assert df.pull_dict(['k1', 'k2'], 'v1', sep=None) == {('a', 1): 10, ('b', 2): 20}
    assert df.pull_dict(['k2'], 'v1') == {'1': 10, '2': 20}
    assert df.pull_dict(['k2'], 'v1', sep=None) == {(1,): 10, (2,): 20}

    # list value: always a list, regardless of sep
    assert df.pull_dict('k1', ['v1', 'v2']) == {'a': [10, 'x'], 'b': [20, 'y']}
    assert df.pull_dict('k1', ['v1', 'v2'], sep=None) == {'a': [10, 'x'], 'b': [20, 'y']}
    assert df.pull_dict('k1', ['v1']) == {'a': [10], 'b': [20]}

    # both lists
    assert df.pull_dict(['k1', 'k2'], ['v1', 'v2'], sep=None) == {
        ('a', 1): [10, 'x'], ('b', 2): [20, 'y']}

    # sep is ignored when both are strings
    assert df.pull_dict('k1', 'v1', sep=None) == {'a': 10, 'b': 20}

def test_relocate_before():
    """Can relocate before columns"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.relocate('y', 'z', before = 'x')
    expected = df.select('y', 'z', 'x')
    assert actual.equals(expected), "relocate before failed"
    assert type(actual) == tp.tibble, "relocate didn't return a tibble"

def test_relocate_after():
    """Can relocate after columns"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.relocate('z', 'y', after = 'x')
    expected = df.select('x', 'z', 'y')
    assert actual.equals(expected), "relocate after failed"

def test_relocate_empty():
    """Can relocate to the beginning"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.relocate('z', 'y')
    expected = df.select('z', 'y', 'x')
    assert actual.equals(expected), "relocate to the beginning failed"

def test_rename_dplyr_kwargs():
    """Can rename - dplyr interface (kwargs)"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.rename(new_x = 'x', new_y = 'y')
    expected = tp.tibble({'new_x': range(3), 'new_y': range(3), 'z': range(3)})
    assert actual.equals(expected), "dplyr rename failed"
    assert type(actual) == tp.tibble, "rename didn't return a tibble"

def test_rename_dplyr_strings():
    """Can rename - dplyr interface (strings)"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.rename('new_x', 'x', 'new_y', 'y')
    expected = tp.tibble({'new_x': range(3), 'new_y': range(3), 'z': range(3)})
    assert actual.equals(expected), "dplyr rename failed"

def test_rename_pandas():
    """Can rename - pandas interface"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.rename({'x': 'new_x', 'y': 'new_y'})
    expected = tp.tibble({'new_x': range(3), 'new_y': range(3), 'z': range(3)})
    assert actual.equals(expected), "pandas rename failed"

def test_replace_null():
    """Can replace nulls"""
    df = tp.tibble(x = [0, None], y = [None, None])
    actual = df.replace_null(dict(x = 1, y = 2))
    expected = tp.tibble(x = [0, 1], y = [2, 2])
    assert actual.equals(expected), "replace_null method failed"
    assert type(actual) == tp.tibble, "replace_null didn't return a tibble"

def test_replace_fill_missing_labels_nested():
    """Can replace partial value labels with original values"""
    df = tp.tibble({'x': [1, 2, 3]})
    actual = df.replace({'x': {1: 'a', 2: 'b'}})
    expected = tp.tibble({'x': ['a', 'b', '3']})
    assert actual.equals(expected), "replace partial labels failed"
    assert type(actual) == tp.tibble, "replace didn't return a tibble"

def test_replace_fill_missing_labels_flat():
    """Can replace partial value labels with pandas-style mapping"""
    df = tp.tibble({'x': [1, 2, 3], 'y': [4, 5, 6]})
    actual = df.replace({1: 'a', 2: 'b'})
    expected = tp.tibble({'x': ['a', 'b', '3'], 'y': [4, 5, 6]})
    assert actual.equals(expected), "flat replace partial labels failed"

def test_replace_without_fill_missing_labels():
    """Can keep old replace behavior when label filling is disabled"""
    df = tp.tibble({'x': [1, 2, 3]})
    actual = df.replace({'x': {1: 10, 2: 20}}, fill_missing_labels=False)
    expected = tp.tibble({'x': [10, 20, 3]})
    assert actual.equals(expected), "replace without partial label fill failed"

def test_replace_ignores_missing_vars():
    """Variables in rep that are not in the data are ignored by default"""
    df = tp.tibble({'x': [1, 2]})
    actual = df.replace({'x': {1: 'a', 2: 'b'}, 'z': {1: 'c'}})
    expected = tp.tibble({'x': ['a', 'b']})
    assert actual.equals(expected), "replace didn't ignore missing variable"
    actual = df.replace({'z': {1: 'c'}})
    assert actual.equals(df), "replace with only missing variables changed data"

def test_replace_strict_missing_vars():
    """strict=True raises if a variable in rep is not in the data"""
    df = tp.tibble({'x': [1, 2]})
    with pytest.raises(ValueError, match="z"):
        df.replace({'x': {1: 'a'}, 'z': {1: 'c'}}, strict=True)
    actual = df.replace({'x': {1: 'a', 2: 'b'}}, strict=True)
    assert actual.equals(tp.tibble({'x': ['a', 'b']})), "strict replace failed"

def test_set_names():
    """Can set_names"""
    df = tp.tibble(x = range(3), y = range(3))
    actual = df.set_names(['a', 'b'])
    expected = tp.tibble(a = range(3), b = range(3))
    assert actual.equals(expected), "set_names failed"
    assert type(actual) == tp.tibble, "set_names didn't return a tibble"

def test_select():
    """Can select columns"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.select('x', 'z')
    expected = df[['x', 'z']]
    assert actual.equals(expected), "select failed"
    assert type(actual) == tp.tibble, "select didn't return a tibble"

def test_separate():
    """Can separate"""
    df = tp.tibble(x = ['a_a', 'b_b', 'c_c'])
    actual = df.separate('x', into = ['left', 'right']).arrange('left')
    expected = tp.tibble(left = ['a', 'b', 'c'], right = ['a', 'b', 'c'])
    assert actual.equals(expected), "separate failed"
    assert type(actual) == tp.tibble, "separate didn't return a tibble"

def test_slice():
    """Can slice"""
    df = tp.tibble({'x': range(3), 'y': ['a', 'a', 'b']})
    actual = df.slice(0, 2)
    expected = tp.tibble({'x': [0, 2], 'y': ['a', 'b']})
    assert actual.equals(expected), "slice failed"
    assert type(actual) == tp.tibble, "slice didn't return a tibble"

def test_slice_head():
    """Can slice_head"""
    df = tp.tibble({'x': range(3), 'y': ['a', 'a', 'b']})
    actual = df.slice_head(2)
    expected = tp.tibble({'x': [0, 1], 'y': ['a', 'a']})
    assert actual.equals(expected), "slice_head failed"
    assert type(actual) == tp.tibble, "slice_head didn't return a tibble"

def test_slice_tail():
    """Can slice_tail by group"""
    df = tp.tibble({'x': range(3), 'y': ['a', 'a', 'b']})
    actual = df.slice_tail(2)
    expected = tp.tibble({'x': [1, 2], 'y': ['a', 'b']})
    assert actual.equals(expected), "slice_tail failed"
    assert type(actual) == tp.tibble, "slice_tail didn't return a tibble"

def test_summarise():
    """Can use summarise alias"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.summarise(avg_x = col('x').mean())
    expected = tp.tibble({'avg_x': [1]})
    assert actual.equals(expected), "summarise failed"

def test_summarize():
    """Can use summarize"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    actual = df.summarize(avg_x = col('x').mean())
    expected = tp.tibble({'avg_x': [1]})
    assert actual.equals(expected), "ungrouped summarize failed"
    assert type(actual) == tp.tibble, "summarize didn't return a tibble"

def test_summarize_grouped():
    """Can use summarize by group"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': ['a', 'a', 'b']})
    actual = df.summarize(avg_x = col('x').mean(), by = 'z').arrange('z')
    expected = tp.tibble(z = ['a', 'b'], avg_x = [.5, 2])
    assert actual.equals(expected), "grouped summarize failed"

def test_summarize_across():
    """Can use summarize_across"""
    df = tp.tibble(x = range(3), y = range(3), z = range(3))
    actual = df.summarize(tp.across(['x', 'y'], tp.max, names_prefix = "max_"),
                          avg_x = col('x').mean())
    expected = tp.tibble({'max_x': [2], 'max_y': [2], 'avg_x': [1]})
    assert actual.equals(expected), "ungrouped summarize across failed"

def test_to_dict():
    """Can convert to a dictionary"""
    df = tp.tibble({'x': range(3), 'y': range(3)})
    assert type(df.to_dict()) == dict

def test_to_polars():
    """Can convert to a polars DataFrame"""
    df = tp.tibble({'x': range(3), 'y': range(3), 'z': range(3)})
    assert isinstance(df.to_polars(), pl.DataFrame), "to_polars failed"

def test_unite():
    """Can unite columns"""
    df = tp.tibble(a = ["a", "a", "a"], b = ["b", "b", "b"], c = range(3))
    actual = df.unite("new_col", ["a", "b"])
    expected = tp.tibble(new_col = ["a_b"] * 3, c = range(3))
    assert actual.equals(expected), "unite failed"
    assert type(actual) == tp.tibble, "unite didn't return a tibble"

def test_funs_in_a_row():
    """Tests if shallow copy is working properly"""
    df = tp.tibble(x = range(3), y = range(3), z = range(3))
    df.distinct()
    df.drop('x')
    df.drop_null()
    df.filter(col('x') < 7)
    df.head()
    df.mutate(col('x') * 2)
    df.relocate('y', before = 'x')
    df.rename({'x': 'new_x'})
    df.select('x', 'y')
    df.slice(1)
    df.slice_head()
    df.slice_tail()
    df.tail()
    df.arrange('x', 'y')
    assert True, "Functions in a row failed"


_TESTED_TIBBLE_METHODS = {
    "arrange", "bind_cols", "bind_rows", "clone", "count", "crossing",
    "distinct", "drop", "drop_null", "equals", "fill", "filter",
    "full_join", "glimpse", "group_by", "head", "inner_join", "iterrows",
    "left_join", "mutate", "names", "ncol", "nest", "nrow",
    "pivot_longer", "pivot_wider", "print", "pull", "pull_dict", "relevel",
    "relocate", "rename", "replace", "replace_null", "save_data",
    "select", "separate", "set_names", "slice", "slice_head",
    "slice_tail", "summarise", "summarize", "tail", "tab", "to_csv",
    "to_dict", "to_dta", "to_excel", "to_latex", "to_pandas",
    "to_parquet", "to_polars", "unite", "unnest",
    "colnames", "descriptive_statistics", "freq",
}


def test_all_public_tibble_methods_are_covered():
    public_methods = {
        name for name, member in tp.tibble.__dict__.items()
        if not name.startswith("_")
        and (inspect.isfunction(member) or isinstance(member, property))
    }
    assert public_methods - _TESTED_TIBBLE_METHODS == set()


def test_equals_checks_null_equality_option():
    df1 = tp.tibble(x=[1, None])
    df2 = tp.tibble(x=[1, None])
    assert df1.equals(df2)
    assert not df1.equals(df2, null_equal=False)


def test_distinct_keep_all_false():
    df = tp.tibble(x=["a", "a", "b"], y=[1, 2, 3])
    actual = df.distinct("x", keep_all=False).arrange("x")
    expected = tp.tibble(x=["a", "b"])
    assert actual.equals(expected)


def test_head_and_tail_aliases():
    df = tp.tibble(x=range(4), group=["a", "a", "b", "b"])
    assert df.head(2).equals(tp.tibble(x=[0, 1], group=["a", "a"]))
    assert df.tail(2).equals(tp.tibble(x=[2, 3], group=["b", "b"]))
    actual = df.head(1, by="group").arrange("group")
    expected = tp.tibble(x=[0, 2], group=["a", "b"])
    assert actual.equals(expected)


def test_fill_directions_and_grouping():
    df = tp.tibble(group=["a", "a", "b", "b"], x=[None, 1, None, 2])
    actual = df.fill("x", direction="up", by="group").arrange("group", "x")
    expected = tp.tibble(group=["a", "a", "b", "b"], x=[1, 1, 2, 2])
    assert actual.equals(expected)

    df2 = tp.tibble(x=[None, 1, None])
    assert df2.fill("x", direction="downup").equals(tp.tibble(x=[1, 1, 1]))


def test_join_with_explicit_keys_and_suffix():
    df1 = tp.tibble(left_id=[1, 2], value=["left-a", "left-b"])
    df2 = tp.tibble(right_id=[2, 3], value=["right-b", "right-c"])
    actual = df1.inner_join(
        df2,
        left_on="left_id",
        right_on="right_id",
        suffix="_other",
    )
    expected = tp.tibble(left_id=[2], value=["left-b"], value_other=["right-b"])
    assert actual.equals(expected)


def test_pivot_longer_custom_names_and_pull_default():
    df = tp.tibble(id=[1, 2], a=[10, 20], b=[30, 40])
    actual = df.pivot_longer(["a", "b"], names_to="metric", values_to="amount")
    expected = tp.tibble(
        id=[1, 2, 1, 2],
        metric=["a", "a", "b", "b"],
        amount=[10, 20, 30, 40],
    )
    assert actual.equals(expected)
    assert actual.pull().equals(actual.pull("amount"))


def test_relevel_preserves_ordered_factor_in_pandas():
    df = tp.tibble(x=["a", "b", "c", "a"])
    actual = df.relevel("x", "b")
    assert actual.pull("x").cat.get_categories().to_list()[0] == "b"

    pdf = actual.to_pandas()
    assert isinstance(pdf, pd.DataFrame)
    assert list(pdf["x"].cat.categories)[0] == "b"
    assert pdf["x"].cat.ordered


def test_rename_regex_and_tolower():
    df = tp.tibble(ABC=[1], DEF=[2])
    actual = df.rename({"^A": "x_"}, regex=True).rename(tolower=True)
    expected = tp.tibble({"x_bc": [1], "def": [2]})
    assert actual.equals(expected)


def test_replace_null_scalar_values():
    df = tp.tibble(name=["a", None], score=[None, 2], other=[None, 3.5])
    actual = df.replace_null("missing").replace_null(0)
    expected = tp.tibble(name=["a", "missing"], score=[0, 2], other=[0.0, 3.5])
    assert actual.equals(expected)


def test_select_dict_set_and_selector():
    df = tp.tibble(a=[1], b=[2], label=["x"])
    assert df.select({"a": "alpha"}, {"b"}).equals(tp.tibble(alpha=[1], b=[2]))
    assert df.select(pl.selectors.numeric()).equals(tp.tibble(a=[1], b=[2]))


def test_separate_and_unite_keep_source_columns():
    df = tp.tibble(x=["a-1", "b-2"], y=["z", "z"])
    separated = df.separate("x", into=["letter", "number"], sep="-", remove=False)
    assert separated.equals(
        tp.tibble(x=["a-1", "b-2"], y=["z", "z"], letter=["a", "b"], number=["1", "2"])
    )

    united = separated.unite("joined", ["letter", "number"], sep=":", remove=False)
    assert united.select("joined", "letter", "number").equals(
        tp.tibble(joined=["a:1", "b:2"], letter=["a", "b"], number=["1", "2"])
    )


def test_group_by_returns_grouped_tibble():
    grouped = tp.tibble(group=["a", "a", "b"], x=[1, 2, 3]).group_by("group")
    assert isinstance(grouped, tp.TibbleGroupBy)
    actual = grouped.summarize(total=col("x").sum()).arrange("group")
    expected = tp.tibble(group=["a", "b"], total=[3, 3])
    assert actual.equals(expected)


def test_nest_creates_tibble_objects_and_unnest_round_trips():
    df = tp.tibble(group=["a", "a", "b"], x=[1, 2, 3], y=["u", "v", "w"])
    nested = df.nest("group").arrange("group")

    assert nested.names == ["group", "data"]
    assert nested.pull("data").dtype == pl.Object
    assert isinstance(nested.pull("data")[0], tp.tibble)
    assert nested.pull("data")[0].equals(tp.tibble(x=[1, 2], y=["u", "v"]))

    actual = nested.unnest("data").arrange("group", "x")
    assert actual.equals(df.arrange("group", "x"))


def test_nest_string_by_does_not_drop_substring_columns():
    df = tp.tibble(id=[1, 1], i=[10, 20], value=["a", "b"])
    nested = df.nest("id")
    assert nested.pull("data")[0].names == ["i", "value"]


def test_nest_key_data_and_names_sep():
    df = tp.tibble(id=[1, 1], data_x=[10, 20], data_y=["a", "b"], z=[0, 0])
    nested = df.nest("id", data=["data_x", "data_y"], key="data", names_sep="_")

    assert nested.names == ["id", "data"]
    assert nested.pull("data")[0].equals(tp.tibble(x=[10, 20], y=["a", "b"]))


def test_nest_multiple_group_columns():
    df = tp.tibble(group=["a", "a", "a"], subgroup=[1, 1, 2], x=[10, 20, 30])
    actual = df.nest(["group", "subgroup"], key="rows").arrange("subgroup")

    assert actual.names == ["group", "subgroup", "rows"]
    assert actual.pull("rows")[0].equals(tp.tibble(x=[10, 20]))
    assert actual.pull("rows")[1].equals(tp.tibble(x=[30]))


def test_crossing_expands_all_combinations():
    df = tp.tibble(id=[1, 2])
    actual = df.crossing(letter=["a", "b"]).arrange("id", "letter")
    expected = tp.tibble(id=[1, 1, 2, 2], letter=["a", "b", "a", "b"])
    assert actual.equals(expected)


def test_colnames_regex_and_type():
    df = tp.tibble(score_1=[1], score_2=[2.0], label=["x"])
    assert set(df.colnames(regex="score")) == {"score_1", "score_2"}
    assert set(df.colnames(type="numeric")) == {"score_1", "score_2"}


def test_iterrows_yields_named_rows():
    rows = list(tp.tibble(x=[1, 2], y=["a", "b"]).iterrows())
    assert rows == [{"x": 1, "y": "a"}, {"x": 2, "y": "b"}]


def test_descriptive_statistics_includes_categorical_rows_and_type():
    df = tp.tibble(score=[1, 2, None], group=["a", "a", "b"])
    actual = df.descriptive_statistics(
        vars=["score", "group"],
        include_type=True,
    )

    assert {"Variable", "N", "Mean", "Type"}.issubset(set(actual.names))
    assert set(actual.pull("Type").to_list()) == {"Num", "Cat"}
    assert "group (a)" in actual.pull("Variable").to_list()


def test_freq_supports_weights():
    df = tp.tibble(choice=["yes", "no", "yes"], weight=[2.0, 1.0, 3.0])
    actual = df.freq("choice", weights="weight").arrange("choice")

    assert actual.pull("choice").to_list() == ["no", "yes"]
    assert actual.pull("N").to_list() == [1, 2]
    assert [round(x, 2) for x in actual.pull("Freq").to_list()] == [16.67, 83.33]


def test_tab_returns_contingency_table():
    df = tp.tibble(row=["a", "a", "b", "b"], column=["x", "y", "x", "x"])
    actual = df.tab("row", "column", stat="both")

    assert actual.names == ["row", "x", "y", "Total"]
    assert actual.filter(col("row") == "a").pull("x")[0] == "25.0 % (1)"
    assert actual.filter(col("row") == "Total").pull("Total")[0] == "100.0 % (4)"


@pytest.mark.parametrize("normalize", ["all", "row", "columns"])
@pytest.mark.parametrize("groups", [None, "group"])
def test_tab_n_returns_counts(normalize, groups):
    df = tp.tibble(
        row=["a", "a", "b", "b"] * 2,
        column=["x", "y", "x", "x"] * 2,
        group=["g1"] * 4 + ["g2"] * 4,
    )
    actual = df.tab("row", "column", stat="n", normalize=normalize, groups=groups)
    expected = {"row": ["a", "b", "Total"], "x": [1, 2, 3],
                "y": [1, 0, 1], "Total": [2, 2, 4]}
    if groups:
        expected = {"group": ["g1"] * 3 + ["g2"] * 3,
                    **{key: values * 2 for key, values in expected.items()}}
    else:
        expected = {key: values if key == "row" else [2 * n for n in values]
                    for key, values in expected.items()}
    assert actual.to_dict(as_series=False) == expected


@pytest.mark.parametrize("stat", ["n", "perc", "both"])
@pytest.mark.parametrize("margins_name", ["Total", "Overall"])
def test_tab_grouped_total_column_is_last(stat, margins_name):
    df = tp.tibble(
        code=[1.0, 1.0, 2.0],
        party=["Democrats", "Democrats", "Republicans"],
        response=[1.0, 1.0, 0.0],
    )
    actual = df.tab("party", "response", groups="code", stat=stat,
                    margins_name=margins_name)

    assert actual.names == ["code", "party", "1.0", "0.0", margins_name]
    expected_totals = {
        "n": [2, 2, 1, 1],
        "perc": [100.0] * 4,
        "both": ["100.0 % (2)"] * 2 + ["100.0 % (1)"] * 2,
    }
    assert actual.pull(margins_name).to_list() == expected_totals[stat]


def test_tab_perc_returns_percentages():
    df = tp.tibble(row=["a", "a", "b", "b"], column=["x", "y", "x", "x"])
    actual = df.tab("row", "column", stat="perc")
    assert actual.to_dict(as_series=False) == {
        "row": ["a", "b", "Total"], "x": [25.0, 50.0, 75.0],
        "y": [25.0, 0.0, 25.0], "Total": [50.0, 50.0, 100.0],
    }


def test_to_dict_as_lists():
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    assert df.to_dict(as_series=False) == {"x": [1, 2], "y": ["a", "b"]}


def test_to_csv_writes_file(tmp_path):
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    base = tmp_path / "data"
    df.to_csv(fn=str(base), ext="csv", silently=True, separator="|")

    assert (tmp_path / "data.csv").read_text().splitlines() == ["x|y", "1|a", "2|b"]


def test_to_parquet_writes_file(tmp_path):
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    base = tmp_path / "data"
    df.to_parquet(fn=str(base), ext="parquet", silently=True)

    actual = tp.from_polars(pl.read_parquet(tmp_path / "data.parquet"))
    assert actual.equals(df)


def test_to_dta_writes_file(tmp_path):
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    base = tmp_path / "data"
    df.to_dta(fn=str(base), ext="dta", silently=True, write_index=False)

    assert (tmp_path / "data.dta").exists()


def test_to_excel_writes_file(tmp_path):
    pytest.importorskip("xlsxwriter")
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    base = tmp_path / "data"
    df.to_excel(fn=str(base), ext="xlsx", silently=True)

    assert (tmp_path / "data.xlsx").exists()


def test_to_latex_returns_string_and_writes_file(tmp_path):
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    latex = df.to_latex(caption="Caption", label="tab:test", scale=False)
    assert "\\begin{table}" in latex
    assert "\\caption{Caption}" in latex

    out = tmp_path / "table.tex"
    assert df.to_latex(fn=str(out), scale=False) is None
    assert "\\begin{table}" in out.read_text()


@pytest.mark.parametrize("longtable", [False, True])
def test_to_latex_group_rows_preserves_factor_order(longtable):
    df = tp.tibble(group=["low", "top_rank", "middle", "top_rank"],
                   item=["L", "T1", "M", "T2"])
    levels = ["top_rank", "unused", "middle", "low"]
    factor_df = df.mutate(group=tp.as_factor("group", levels=levels))

    def group_rows(frame):
        latex = frame.to_latex(group_rows_by="group", escape=True, longtable=longtable)
        return [line for line in latex.splitlines()
                if line.startswith((r"\addlinespace[0.3em]\multicolumn", r"\hspace{1em}"))]

    def heading(label):
        return r"\addlinespace[0.3em]\multicolumn{1}{l}{ \textbf{" + label + r"} }\\"

    top = [heading(r"top\_rank"), r"\hspace{1em}T1 \\", r"\hspace{1em}T2 \\"]
    middle = [heading("middle"), r"\hspace{1em}M \\"]
    low = [heading("low"), r"\hspace{1em}L \\"]
    assert group_rows(factor_df) == top + middle + low
    assert group_rows(df) == low + middle + top


def test_to_latex_escape():
    df = tp.tibble(pct_x=["10%", "a_b & c"])
    # False: nothing escaped
    latex = df.to_latex(escape=False, scale=False)
    assert "10%" in latex and "pct_x" in latex
    # True: all special characters escaped
    latex = df.to_latex(escape=True, scale=False)
    assert "10\\%" in latex and "pct\\_x" in latex and "a\\_b \\& c" in latex
    # list: only the selected characters escaped
    latex = df.to_latex(escape=['%'], scale=False)
    assert "10\\%" in latex and "pct_x" in latex and "a_b" in latex
    # escaping does not break line breaks inside cells
    latex = tp.tibble(x=["a_b\nc"]).to_latex(escape=True, scale=False)
    assert "\\makecell{a\\_b\\\\c}" in latex
    with pytest.raises(AssertionError):
        df.to_latex(escape=['@'])


def test_to_latex_longtable_caption_and_label():
    df = tp.tibble(x=["x", "a", "x"], y=[1, 2, 3])

    def first_head(latex):
        return latex[:latex.index("\\endfirsthead")]

    # caption and label: printed once on the first page, repeated on the others
    latex = df.to_latex(longtable=True, caption="Caption", label="tab:a")
    assert "\\begin{longtable}{ll}\n\\caption{Caption}\\label{tab:a}\\\\\n\\toprule" in latex
    assert first_head(latex).count("\\caption") == 1
    assert latex.count("\\caption[]{Caption}\\\\") == 1
    assert latex.count("\\label{tab:a}") == 1
    # caption without label
    latex = df.to_latex(longtable=True, caption="Caption")
    assert "\\begin{longtable}{ll}\n\\caption{Caption}\\\\\n\\toprule" in latex
    assert "\\label" not in latex
    # label without caption: no caption, and no empty row for the label
    latex = df.to_latex(longtable=True, label="tab:a")
    assert "\\begin{longtable}{ll}\n\\noalign{\\label{tab:a}}\n\\toprule" in latex
    assert "\\caption" not in latex
    # neither
    latex = df.to_latex(longtable=True)
    assert "\\begin{longtable}{ll}\n\\toprule" in latex
    assert "\\caption" not in latex and "None" not in latex
    # no table environment to convert (position=None)
    latex = df.to_latex(longtable=True, caption="Caption", position=None)
    assert "{table}" not in latex and "{tabular}" not in latex
    assert latex.count("\\begin{longtable}") == 1 and latex.count("\\end{longtable}") == 1
    # a row of the body equal to the header row is not taken for the header
    body = latex[latex.index("\\endlastfoot"):latex.index("\\end{longtable}")]
    assert [row for row in body.splitlines() if row.endswith("\\\\")] == \
        ["x  &  1 \\\\", "a  &  2 \\\\", "x  &  3 \\\\"]
    one = tp.tibble(x=["x", "a"]).to_latex(longtable=True)
    assert one.count("\\endhead") == 1
    assert one[one.index("\\endlastfoot"):].count("x \\\\") == 1


STAMP = "Placeholder\n(simulated data)"


def test_to_latex_without_stamp_is_unchanged():
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    for kws in ({}, {"longtable": True}, {"stamp": ""}, {"stamp": None}, {"stamp": "  "}):
        latex = df.to_latex(caption="Caption", **kws)
        assert "stamp" not in latex and "rotatebox" not in latex
    assert df.to_latex(stamp="") == df.to_latex()
    assert "\\resizebox{\\ifdim\\width>\\linewidth" in df.to_latex()


def test_to_latex_stamp_defaults():
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    latex = df.to_latex(caption="Caption", label="tab:test", stamp=STAMP,
                        footnotes={"l": "A note."})
    # same look as the default placeholder: 45 degrees, light red, Huge, bold
    assert ("\\rotatebox[origin=c]{45}{\\textcolor{red!25!white}{\\Huge\\bfseries"
            in latex)
    assert "Placeholder\\\\(simulated data)" in latex
    # self-contained: no custom command, the table is boxed and measured
    assert "\\placeholdertable" not in latex
    assert latex.count("\\begin{table}") == 1 and latex.count("\\end{table}") == 1
    assert "\\sbox4{\\begin{tabular}{ll}" in latex
    assert "\\caption{Caption}" in latex and "\\label{tab:test}" in latex
    # footnotes are measured apart, so the stamp is centered between the rules
    assert "\\sbox6{\\begin{tabular}{ll}\n\\multicolumn{2}{l}{A note.}\\\\" in latex
    # scaled to the line width, and stamp shrunk if larger than the table
    assert "\\ifdim\\wd4>\\linewidth" in latex
    assert "\\ifdim\\wd6>\\wd4" in latex

    latex = df.to_latex(stamp=STAMP, scale=False, stamp_features={"fit": False})
    assert "\\resizebox" not in latex


def test_to_latex_stamp_features():
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    latex = df.to_latex(stamp="Draft", stamp_features={
        "color": "gray!40", "size": "large", "angle": 30, "bold": False,
        "align": "l", "layer": "front"})
    assert "\\rotatebox[origin=c]{30}{\\textcolor{gray!40}{\\large\\renewcommand" in latex
    assert "\\begin{tabular}{@{}l@{}}Draft\\end{tabular}" in latex
    # 'front' prints the stamp after the table, 'back' before it
    assert "\\usebox4\\makebox[0pt][r]" in latex
    assert "\\makebox[0pt][l]" in df.to_latex(stamp="Draft")

    latex = df.to_latex(stamp="Draft", stamp_features={"size": 30})
    assert "\\fontsize{30}{36}\\selectfont\\bfseries" in latex

    for bad in ({"colour": "red"}, {"size": "enormous"}, {"size": -1},
                {"angle": "45"}, {"align": "x"}, {"layer": "top"}, {"fit": 1}):
        with pytest.raises(ValueError):
            df.to_latex(stamp="Draft", stamp_features=bad)
    with pytest.raises(TypeError):
        df.to_latex(stamp="Draft", stamp_features=["color"])
    # features are only checked when there is a stamp
    assert df.to_latex(stamp_features={"colour": "red"}) == df.to_latex()


@pytest.mark.parametrize("kws", [{}, {"tabular": True}, {"longtable": True},
                                 {"longtable": True, "rotate": True},
                                 {"footnotes": {"l": "Note."}, "stamp_features": {"layer": "front"}}])
def test_to_latex_has_no_comment_character(kws):
    # the code must survive a later escape of every "%" (see the stamp code)
    df = tp.tibble(g=["a", "a", "b"], x=[1, 2, 3], y=["u", "v", "w"])
    for stamp in ("", STAMP):
        latex = df.to_latex(caption="Caption", label="tab:a", stamp=stamp,
                            group_rows_by="g", **kws)
        assert "%" not in latex


@pytest.mark.parametrize("rotate", [False, True])
def test_to_latex_stamp_longtable(rotate):
    df = tp.tibble(g=["a", "a", "b"], x=[1, 2, 3], y=["u", "v", "w"])
    latex = df.to_latex(caption="Caption", stamp=STAMP, longtable=True,
                        group_rows_by="g", rotate=rotate)
    # definitions come before the table and need no package of their own
    assert latex.index("\\protected\\def\\tpstampanchor") < latex.index("\\begin{longtable}")
    assert "\\usepackage" not in latex
    # every row of the body is an anchor (3 rows and 2 group titles)
    assert [f"\\noalign{{\\tpstampanchor{{{i}}}}}" in latex for i in range(1, 7)] == \
        [True] * 5 + [False]
    # rules of the two headers and the two footers save their positions
    assert latex.count("\\noalign{\\tpstamprec{T@\\the\\value{page}}}\\toprule") == 2
    assert latex.count("\\bottomrule\\noalign{\\tpstamprec{B@\\the\\value{page}}}") == 2
    assert latex.count("\\tpstamprec{L}\\hfill\\tpstamprec{R}") == 1
    # same table and stamp give the same code
    assert latex == df.to_latex(caption="Caption", stamp=STAMP, longtable=True,
                                group_rows_by="g", rotate=rotate)


@pytest.mark.skipif(shutil.which("pdflatex") is None, reason="needs pdflatex")
def test_to_latex_stamp_compiles(tmp_path):
    df = tp.tibble(g=["a", "a", "b"], x=[1, 2, 3], y=["u", "v\nz", "w"])
    tables = [df.to_latex(caption="Caption", stamp=STAMP, footnotes={"l": "Note."}),
              df.to_latex(stamp=STAMP, tabular=True, stamp_features={"layer": "front"}),
              df.to_latex(caption="Caption", stamp=STAMP, rotate=True),
              df.to_latex(caption="Caption", label="tab:a", stamp=STAMP, longtable=True,
                          group_rows_by="g"),
              df.to_latex(caption="Caption", label="tab:b", stamp=STAMP, longtable=True,
                          rotate=True),
              df.to_latex(caption="Caption", longtable=True),
              df.to_latex(label="tab:c", longtable=True),
              df.to_latex(longtable=True, stamp=STAMP),
              df.to_latex(caption="Caption", longtable=True, position=None)]
    doc = "\n".join(["\\documentclass{article}",
                     "\\usepackage{booktabs,graphicx,xcolor,makecell,longtable,pdflscape,setspace}",
                     "\\begin{document}",
                     "\n\\clearpage\n".join(tables),
                     "\\end{document}"])
    (tmp_path / "doc.tex").write_text(doc)
    for _ in range(2):
        run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "doc.tex"],
                             cwd=tmp_path, capture_output=True, text=True, errors="replace")
        if "not found" in run.stdout and ".sty" in run.stdout:
            pytest.skip("LaTeX packages used by the tables are not installed")
        assert run.returncode == 0, run.stdout[-2000:]
    # the stamp of the multipage tables is placed with positions saved in the .aux
    assert "tpstamp@" in (tmp_path / "doc.aux").read_text()


def test_save_data_writes_requested_copies(tmp_path):
    df = tp.tibble(x=[1, 2], y=["a", "b"])
    df.save_data(str(tmp_path / "data.csv"), copies=["parquet"], silently=True)

    assert (tmp_path / "data.csv").exists()
    assert (tmp_path / "data.parquet").exists()


def test_print_nested_tibble_from_another_import_of_the_package():
    """Nested tibbles created before the package was re-imported still print"""
    import sys
    old = tp.tibble(a=[1, 2], b=[3, 4])
    saved = {m: sys.modules.pop(m) for m in list(sys.modules)
             if m.startswith("tidypolars4sci")}
    try:
        import tidypolars4sci as tp2
        assert not isinstance(old, tp2.tibble)
        nested = pl.DataFrame({"g": ["x"]}).with_columns(
            pl.Series("data", [old], dtype=pl.Object))
        assert "[2x2]" in repr(tp2.from_polars(nested))
    finally:
        for m in [m for m in sys.modules if m.startswith("tidypolars4sci")]:
            del sys.modules[m]
        sys.modules.update(saved)


def test_replace_regex_keeps_empty_column_name():
    """Columns named '' keep their name after a regex replace"""
    df = tp.tibble({'': ['  a', ' b'], 'y': [1, 2]})
    actual = df.replace({'': {"^ *": ''}}, regex=True)
    assert actual.names == ['', 'y']
    assert actual.pull('').to_list() == ['a', 'b']


def test_from_pandas_keeps_empty_column_name():
    pdf = pd.DataFrame({'': ['a', 'b'], 'y': [1, 2]})
    assert tp.from_pandas(pdf).names == ['', 'y']
