"""Frontend tests. They run offline on invented data in a temporary database."""

from pathlib import Path
from types import SimpleNamespace
import sys

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend import adapters, bootstrap, demo, formatting, operations, progress  # noqa: E402

import dashboard_service  # noqa: E402
import database  # noqa: E402
import transaction_service  # noqa: E402

PAGES = ["overview", "risk", "optimization", "rebalancing", "security_analysis", "transactions", "import_data",
         "system_health"]


def patch_providers(monkeypatch, path):
    """Record the originals so monkeypatch undoes everything demo.activate changes."""

    import asset_metadata, database_setup, excel_importer, market_data  # noqa: E401
    import portfolio_pipeline, portfolio_refresh_service, risk_calculator  # noqa: E401

    for module in (database, database_setup, portfolio_pipeline, portfolio_refresh_service):
        monkeypatch.setattr(module, "DATABASE_PATH", path)
    for module, name in (
        (market_data, "DEFAULT_BENCHMARKS"), (market_data, "download_ticker_prices"),
        (asset_metadata, "download_yahoo_metadata"), (excel_importer, "download_split_history"),
        (transaction_service, "download_split_history_strict"), (risk_calculator, "get_us_10_year_treasury_rate"),
    ):
        monkeypatch.setattr(module, name, getattr(module, name))
    demo.activate(path)


@pytest.fixture
def portfolio(tmp_path, monkeypatch):
    patch_providers(monkeypatch, tmp_path / "demo.sqlite3")
    demo.build()
    return tmp_path / "demo.sqlite3"


@pytest.fixture
def no_portfolio(tmp_path, monkeypatch):
    path = tmp_path / "missing.sqlite3"
    patch_providers(monkeypatch, path)
    return path


def workbook_bytes(tmp_path) -> bytes:
    path = tmp_path / "source.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for sheet, frame in demo.demo_workbook().items():
            frame.to_excel(writer, sheet_name=sheet, index=False)
    return path.read_bytes()


def run_page(name: str) -> AppTest:
    script = f"from frontend.views import {name}\n{name}.render()\n"
    return AppTest.from_string(script, default_timeout=60).run()


def click(app: AppTest, label: str) -> AppTest:
    return next(b for b in app.button if b.label == label).click().run()


# Formatting


def test_formatting_follows_the_handoff_examples():
    assert formatting.percent(0.887) == "88.70%"
    assert formatting.percent(0.887, turkish=True) == "%88.70"
    assert formatting.percent(-0.05, signed=True) == "-5.00%"
    assert formatting.usd(-1234.5) == "-$1,234.50"
    assert formatting.usd(-0.0001, signed=True) == "$0.00"
    assert formatting.shares(1.23456789) == "1.234568"
    for function in (formatting.usd, formatting.percent, formatting.price, formatting.shares, formatting.ratio,
                     formatting.date, formatting.integer):
        assert function(None) == function(float("nan")) == "—"


def test_formatting_does_not_change_source_values():
    frame = pd.DataFrame({"value": [0.123456789, 2 / 3]})
    before = frame.copy(deep=True)
    frame["value"].map(formatting.percent)
    pd.testing.assert_frame_equal(frame, before)


# Input checks


@pytest.mark.parametrize("change, name", [
    ({"min_weight": 0.3, "max_weight": 0.2}, "weights"), ({"max_weight": 1.2}, "weights"),
    ({"lookback_years": 0}, "lookback_years"), ({"minimum_observations": 1}, "minimum_observations"),
    ({"frontier_points": 1}, "frontier_points"), ({"cash_reserve": 1.0}, "cash_reserve"),
    ({"selected_tickers": ["A"]}, "selected_tickers"), ({"risk_free_rate": 4.0}, "risk_free_rate"),
])
def test_invalid_optimization_inputs_are_rejected(change, name):
    from frontend.state import DEFAULT_OPTIMIZATION

    assert adapters.optimization_errors(DEFAULT_OPTIMIZATION) == []
    assert name in adapters.optimization_errors({**DEFAULT_OPTIMIZATION, **change})


def test_date_range_and_period_filters():
    assert adapters.valid_date_range("2026-01-01", "2026-01-01")
    assert not adapters.valid_date_range("2026-01-02", "2026-01-01")
    assert adapters.period_start("2026-12-22", "YTD") == "2026-01-01"
    assert adapters.period_start("2026-12-22", "3M") == "2026-09-22"
    assert adapters.period_start("2026-12-22", "ALL") is None


# Agreement with the backend


@pytest.mark.parametrize("start, end", [(None, None), ("2024-07-01", "2025-06-30")])
def test_drawdown_chart_matches_backend_maximum_drawdown(portfolio, start, end):
    history = dashboard_service.get_portfolio_history(start, end)
    summary = dashboard_service.get_risk_dashboard_data(start, end)["summary"]
    assert adapters.drawdown_series(history).min() == pytest.approx(summary["portfolio_maximum_drawdown"], abs=1e-9)


def test_drawdown_accepts_empty_history():
    assert adapters.drawdown_series(pd.DataFrame()).empty


def test_demo_portfolio_passes_every_backend_check(portfolio):
    health = dashboard_service.get_portfolio_health()
    assert health["is_valid"]
    assert health["summary"]["passed_checks"] == 11


# Progress and writes


def event(index, status):
    return SimpleNamespace(stage_index=index, total_stages=8, stage_key="x", stage_name=f"Stage {index}",
                           status=status, message=f"message {index}", progress=index / 8)


def test_progress_log_handles_every_status():
    log = progress.ProgressLog()
    for item in (event(1, "started"), event(1, "completed"), event(2, "started"), event(2, "failed")):
        log.add(item)
    assert log.lines() == ["✓ 1/8  message 1", "✕ 2/8  Stage 2: message 2"]
    assert log.failed and log.fraction == 0.25


def test_caches_are_cleared_only_after_success():
    cleared = []

    def fail(progress):
        raise RuntimeError("download failed")

    with pytest.raises(RuntimeError):
        operations.run_write(fail, lambda e: None, clear_caches=lambda: cleared.append(1))
    assert cleared == []
    assert operations.run_write(lambda p: "ok", lambda e: None, clear_caches=lambda: cleared.append(1)) == "ok"
    assert cleared == [1]


def test_second_write_is_refused_while_one_is_running():
    def nested(progress):
        with pytest.raises(operations.OperationBusy):
            operations.run_write(lambda p: None, lambda e: None, clear_caches=lambda: None)

    operations.run_write(nested, lambda e: None, clear_caches=lambda: None)


def test_click_during_a_write_does_not_leave_the_database_halfway(portfolio):
    """Streamlit interrupts scripts with a BaseException; the write must still finish."""

    class Interruption(BaseException):
        pass

    def interrupted(progress_event):
        raise Interruption

    before = len(transaction_service.list_cash_movements())
    with pytest.raises(Interruption):
        operations.run_write(
            lambda progress: transaction_service.add_cash_movement(
                "2026-12-01", "DEPOSIT", 50.0, progress_callback=progress),
            interrupted, clear_caches=lambda: None)
    assert len(transaction_service.list_cash_movements()) == before + 1
    assert dashboard_service.get_portfolio_health()["is_valid"]


def test_failed_import_restores_the_previous_portfolio(portfolio, tmp_path, monkeypatch):
    import market_data
    from frontend.views.import_data import import_workbook

    before = dashboard_service.get_portfolio_overview()

    def offline(**request):
        raise ConnectionError("offline")

    monkeypatch.setattr(market_data, "download_ticker_prices", offline)
    with pytest.raises(RuntimeError, match="downloads failed"):
        import_workbook(workbook_bytes(tmp_path), None)
    assert dashboard_service.get_portfolio_overview() == before


def test_workbook_import_runs_all_eight_stages(no_portfolio, tmp_path):
    from frontend.views.import_data import import_workbook

    assert bootstrap.database_state()[0] == "missing"
    events = []
    result = import_workbook(workbook_bytes(tmp_path), events.append)
    assert [e.stage_index for e in events if e.status == "completed"] == list(range(1, 9))
    assert not result.excel_path.exists()
    assert bootstrap.database_state()[0] == "ready"


# Stock splits


def split_download(ticker_with_split):
    return lambda ticker: [(pd.Timestamp("2024-06-10"), 10.0)] if ticker == ticker_with_split else []


def test_import_is_undone_when_the_importer_misses_a_split(portfolio, tmp_path, monkeypatch):
    """The importer swallows a failed split download and all 11 checks still pass."""

    from frontend import splits
    from frontend.views.import_data import import_workbook

    transaction_service.add_cash_movement("2026-12-01", "DEPOSIT", 50.0, progress_callback=None)
    before = dashboard_service.get_portfolio_overview()
    history = {"ALFA.D": [(pd.Timestamp("2024-06-10"), 10.0)]}
    with pytest.raises(splits.SplitMismatch, match="ALFA.D"):
        import_workbook(workbook_bytes(tmp_path), None, history)
    assert dashboard_service.get_portfolio_overview() == before


def test_import_accepts_correctly_applied_splits(no_portfolio, tmp_path, monkeypatch):
    import excel_importer
    from frontend.views.import_data import import_workbook

    history = {"ALFA.D": [(pd.Timestamp("2024-06-10"), 10.0)]}
    monkeypatch.setattr(excel_importer, "download_split_history", lambda tickers: history)
    import_workbook(workbook_bytes(tmp_path), None, history)
    trades = transaction_service.list_trades().query("ticker == 'ALFA.D'")
    assert trades["split_factor"].tolist() == [10.0, 1.0, 1.0]


def test_split_download_reports_failures_per_ticker(monkeypatch):
    from frontend import splits

    def strict(ticker):
        if ticker == "BAD":
            raise RuntimeError("offline")
        return []

    monkeypatch.setattr(transaction_service, "download_split_history_strict", strict)
    assert splits.download(["BAD", "GOOD"]) == ({"GOOD": []}, {"BAD": "offline"})


def test_health_page_lists_prices_far_from_the_market(portfolio):
    from frontend import price_check

    assert price_check.check_portfolio()[0].empty
    trade = transaction_service.list_trades().query("ticker == 'BETA.D'").iloc[0]
    transaction_service.edit_trade(
        int(trade.trade_id), trade.date, "BETA.D", "Buy", trade.raw_shares, trade.raw_price_usd * 1.5,
        trade.commission_usd, progress_callback=None)
    found, total = price_check.check_portfolio()
    assert found["trade_id"].tolist() == [trade.trade_id]
    assert found["difference"].iloc[0] == pytest.approx(0.5)
    app = run_page("system_health")
    assert not app.exception and any("1" in w.value for w in app.warning)


# Template and uploaded workbook


def template_sheets():
    from frontend import workbook

    return workbook.read(workbook.TEMPLATE_PATH)


def test_template_covers_every_scenario_and_passes_the_importer(monkeypatch):
    import excel_importer
    from frontend import workbook

    monkeypatch.setattr(excel_importer, "download_split_history", lambda tickers: {
        t: [(pd.Timestamp("2024-06-10"), 10.0)] if t == "NVDA" else [] for t in tickers})
    trades, cash, dividends = excel_importer.read_portfolio_excel(workbook.TEMPLATE_PATH)
    assert set(trades["side"]) == {"Buy", "Sell"} and trades["is_gift"].any()
    assert set(trades["split_factor"]) == {1.0, 10.0}
    assert set(cash["type"]) == {"DEPOSIT", "WITHDRAWAL", "INTEREST"}
    for frame in (trades, cash, dividends):
        assert frame["time"].isna().any() and frame["time"].notna().any()


def test_guide_describes_every_template_column():
    from frontend import workbook

    for sheet, frame in template_sheets().items():
        assert set(frame.columns) == {column for names, column, *_ in workbook.GUIDE if sheet in names}


def test_leftover_example_rows_are_found(tmp_path):
    from frontend import workbook

    assert workbook.leftover_examples(demo.demo_workbook()) == []
    mixed = demo.demo_workbook()
    mixed["trades"] = pd.concat([template_sheets()["trades"].iloc[[0]], mixed["trades"]], ignore_index=True)
    assert workbook.leftover_examples(mixed) == ["trades: 2"]
    assert len(workbook.leftover_examples(template_sheets())) == 3


def test_day_first_text_dates_are_refused():
    from frontend import workbook

    frame = pd.DataFrame({"date": ["2024-06-12", "12.06.2024", pd.Timestamp("2024-06-12")]})
    assert workbook.unclear_dates({"trades": frame}) == ["trades 3: 12.06.2024"]
    assert workbook.unclear_dates(template_sheets()) == []


def test_malformed_files_are_left_to_the_importer(tmp_path):
    from io import BytesIO
    from frontend import workbook

    assert "ALFA.D" in workbook.tickers(workbook_bytes(tmp_path))
    assert workbook.tickers(b"not an excel file") == []
    assert workbook.read(BytesIO(b"")) == {}


def test_health_page_reports_a_wrong_split_factor(portfolio, monkeypatch):
    app = click(run_page("system_health"), "Bölünmeleri denetle")
    assert app.success and not app.error
    monkeypatch.setattr(transaction_service, "download_split_history_strict", split_download("ALFA.D"))
    app = click(run_page("system_health"), "Bölünmeleri denetle")
    assert "ALFA.D" in app.error[0].value


# Pages


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(portfolio, page):
    app = run_page(page)
    assert not app.exception
    assert not app.error


@pytest.mark.parametrize("page, button, result", [
    ("risk", "Risk analizini çalıştır", "risk"), ("optimization", "Çalıştır", "optimization"),
    ("rebalancing", "Planı hesapla", "rebalancing"),
    ("security_analysis", "Performans tablosunu hesapla", "performance"),
])
def test_analysis_runs_only_after_the_button(portfolio, page, button, result):
    app = run_page(page)
    assert f"result_{result}" not in app.session_state
    app = click(app, button)
    assert not app.exception and not app.error
    assert f"result_{result}" in app.session_state


def test_impossible_weight_limit_shows_an_error_not_a_result(portfolio):
    app = run_page("optimization")
    next(n for n in app.number_input if n.key == "optimization_max").set_value(5.0).run()
    app = click(app, "Çalıştır")
    assert not app.exception
    assert app.error
    assert "result_optimization" not in app.session_state


def test_rebalancing_needs_a_frontier_result_before_a_point(portfolio):
    app = run_page("rebalancing")
    app.selectbox(key="rebalancing_strategy").set_value("frontier").run()
    assert app.warning
    assert next(b for b in app.button if b.label == "Planı hesapla").disabled


def test_adding_a_deposit_through_the_form(portfolio):
    before = dashboard_service.get_portfolio_overview()["cash_balance_usd"]
    app = run_page("transactions")
    app.session_state["transactions_kind"] = "cash"
    app.run()
    next(n for n in app.number_input if n.key.endswith("_amount")).set_value(125.0)
    app = click(app, "Kaydet")
    assert not app.exception and not app.error
    assert app.success
    assert dashboard_service.get_portfolio_overview()["cash_balance_usd"] == pytest.approx(before + 125)


def test_rejected_trade_reports_the_rollback(portfolio):
    before = len(transaction_service.list_trades())
    app = run_page("transactions")
    fields = {n.key.rsplit("_", 1)[1]: n for n in app.number_input}
    app.text_input[0].set_value("ALFA.D")
    next(s for s in app.selectbox if s.key.endswith("_side")).set_value("Sell")
    fields["shares"].set_value(99999.0)
    fields["price"].set_value(10.0)
    app = click(app, "Kaydet")
    assert not app.exception
    assert app.error and not app.success
    assert len(transaction_service.list_trades()) == before


def test_app_shows_onboarding_without_creating_a_database(no_portfolio):
    app = AppTest.from_file(str(PROJECT_ROOT / "frontend" / "app.py"), default_timeout=60).run()
    assert not app.exception
    assert any("Portföyünüzü yükleyin" in m.value for m in app.markdown)
    assert not no_portfolio.exists()


def test_app_opens_overview_when_data_exists(portfolio):
    app = AppTest.from_file(str(PROJECT_ROOT / "frontend" / "app.py"), default_timeout=60).run()
    assert not app.exception
    assert any("Overview" in m.value for m in app.markdown)


# Architecture rules from FRONTEND_HANDOFF.md


def test_frontend_contains_no_sql():
    for path in (PROJECT_ROOT / "frontend").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "sqlite3" not in text.replace(".sqlite3", ""), path
        for word in ("SELECT ", "INSERT INTO", "DELETE FROM", "UPDATE "):
            assert word not in text, (path, word)
