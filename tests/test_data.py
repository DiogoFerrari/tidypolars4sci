def test_import_mtcars_without_r(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "rpy2", None)
    from tidypolars4sci.data import mtcars as df
    from tidypolars4sci.data import mtcars

    assert df.to_polars().shape == (32, 12)
    assert df is mtcars


def test_import_mtcars_with_cached_loader_modules():
    import subprocess
    import sys
    from textwrap import dedent

    # A failed package import leaves its successfully imported children cached.
    script = dedent("""
        import sys
        import tidypolars4sci.data
        del sys.modules["tidypolars4sci.data"]
        del tidypolars4sci.data
        sys.modules["rpy2"] = None
        from tidypolars4sci.data import mtcars as df
        assert df.to_polars().shape == (32, 12)
    """)
    subprocess.run([sys.executable, "-c", script], check=True)
