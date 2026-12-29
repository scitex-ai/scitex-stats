"""Report the files the selected formats actually overwrite."""

import asyncio


def test_report(tmp_path, monkeypatch):
    import scitex_stats.reporting._pdf as api
    from scitex_stats._mcp._handlers._report import generate_report_handler

    target = tmp_path / "report.pdf"
    html = tmp_path / "report.html"
    target.write_text("unchanged")

    def write(*args, **kwargs):
        html.write_text("new")
        return dict(paths={"html": str(html)}, sections=[], summary={})

    monkeypatch.setattr(api, "report", write)

    def run():
        return asyncio.run(
            generate_report_handler(data=[[1, 2]], output=str(target), formats=["html"])
        )

    first = run()
    assert first["success"] and not first.get("replaced")
    second = run()
    assert second["replaced"] is True
    assert second["replaced_paths"] == [str(html)]
    assert target.read_text() == "unchanged"
