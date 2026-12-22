"""Excel import. Also the first screen when there is no portfolio yet."""

import gc
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import streamlit as st

import database
from frontend import splits
from frontend.bootstrap import is_demo
from frontend.components.errors import show_error
from frontend.components.metrics import header, section
from frontend.operations import OperationBusy, import_with_rollback, run_write
from frontend.progress import ProgressView
from frontend.state import flash, show_flash, t
from portfolio_pipeline import run_portfolio_pipeline

SHEETS = {
    "trades": ["date", "time", "ticker", "side", "shares", "price_usd", "commission_usd", "is_gift"],
    "cash_movements": ["date", "time", "type", "amount_usd"],
    "dividends": ["date", "time", "ticker", "net_dividend_usd"],
}


def template() -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet, columns in SHEETS.items():
            pd.DataFrame(columns=columns).to_excel(writer, sheet_name=sheet, index=False)
    return buffer.getvalue()


def import_workbook(content: bytes, progress, split_history: dict | None = None) -> object:
    """Write the upload to a fixed temporary name, import it, then delete it."""

    def run(workbook: Path):
        result = run_portfolio_pipeline(excel_path=workbook, replace_existing=True, progress_callback=progress)
        splits.require_match(split_history or {})
        return result

    # Windows cannot delete a file that the importer still holds open.
    with TemporaryDirectory(prefix="portfolio_import_", ignore_cleanup_errors=True) as folder:
        workbook = Path(folder) / "portfolio.xlsx"
        workbook.write_bytes(content)
        try:
            return import_with_rollback(
                lambda: run(workbook), has_database=Path(database.DATABASE_PATH).exists())
        finally:
            gc.collect()


def unverified_notice(upload) -> bool:
    """Name the tickers whose splits could not be checked. Return True once accepted."""

    pending = st.session_state.get("import_unverified")
    if upload is None or pending is None or pending["file"] != upload.file_id:
        return False
    show_error(
        t("Şu hisselerin bölünme geçmişi Yahoo Finance'ten alınamadı: {}. Hiçbir veri değiştirilmedi. "
          "İnternet bağlantınızı ve hisse kodlarını kontrol edip yeniden deneyin.",
          "Split history could not be downloaded from Yahoo Finance for: {}. No data was changed. "
          "Check your connection and the tickers, then try again.").format(", ".join(pending["reasons"])),
        "\n".join(f"{ticker}: {reason}" for ticker, reason in pending["reasons"].items()),
    )
    return st.checkbox(t(
        "Bu hisselerin alıştan sonra bölünmediğini kendim kontrol ettim; bölünme yok sayılarak devam edilsin.",
        "I checked that these securities had no split after purchase; continue as if there were none.",
    ), key=f"accept_{upload.file_id}")


def render(onboarding: bool = False) -> None:
    header(
        t("Portföyünüzü yükleyin", "Load your portfolio") if onboarding else t("Veri yükleme", "Import"),
        t("İşlemler Excel'den okunur, fiyatlar Yahoo Finance'ten indirilir",
          "Transactions come from Excel; prices are downloaded from Yahoo Finance"),
    )
    show_flash()
    if is_demo():
        st.warning(t(
            "Demo modundasınız. Gerçek dosyanızı yüklemek için uygulamayı `--demo` olmadan başlatın.",
            "You are in demo mode. To load your own file, start the app without `--demo`.",
        ))
        return

    left, right = st.columns([3, 2], gap="large")
    with right:
        section(t("Beklenen sayfalar", "Expected sheets"))
        for sheet, columns in SHEETS.items():
            st.markdown(f"**{sheet}**  \n" + ", ".join(columns))
        st.caption(t(
            "`is_gift` isteğe bağlıdır. Adet ve fiyatı aracı kurumdaki haliyle girin; hisse bölünmesini sistem düzeltir.",
            "`is_gift` is optional. Enter shares and prices as your broker reports them; the system adjusts for splits.",
        ))
        st.download_button(t("Boş şablonu indir", "Download empty template"), template(), "portfolio_template.xlsx")
    with left:
        section(t("Excel dosyası", "Excel file"))
        upload = st.file_uploader(t("Tüm geçmişi içeren .xlsx dosyası", "An .xlsx file with the full history"), type=["xlsx"])
        confirmed = st.checkbox(t(
            "Dosyanın tüm geçmişi içerdiğini ve mevcut işlemlerin yerine geçeceğini onaylıyorum.",
            "I confirm the file has the full history and will replace the current transactions.",
        ))
        accepted = unverified_notice(upload)
        started = st.button(t("İçe aktar", "Import"), type="primary", disabled=upload is None or not confirmed)
        st.caption(t(
            "Midas PDF ekstreleri şimdilik yalnızca terminalden aktarılır: "
            "`python backend/portfolio_pipeline.py --source midas --replace-existing`",
            "Midas PDF statements can only be imported from the terminal for now: "
            "`python backend/portfolio_pipeline.py --source midas --replace-existing`",
        ))
        if not started:
            return
        content = upload.getvalue()
        with st.spinner(t("Hisse bölünmeleri kontrol ediliyor", "Checking stock splits")):
            history, failed = splits.download(splits.workbook_tickers(content))
        known = st.session_state.get("import_unverified") or {"reasons": {}}
        if failed and not (accepted and set(failed) <= set(known["reasons"])):
            st.session_state["import_unverified"] = {"file": upload.file_id, "reasons": failed}
            st.rerun()
        had_database = Path(database.DATABASE_PATH).exists()

        def finished(result) -> None:
            checks = result.stage_results["validation"]
            flash(t(
                "Portföy {:.0f} saniyede yüklendi. {}/{} kontrol geçti.",
                "Portfolio loaded in {:.0f} seconds. {}/{} checks passed.",
            ).format(result.elapsed_seconds, checks["passed_checks"], checks["total_checks"]))
            st.session_state.pop("import_unverified", None)
            st.session_state["go_to_overview"] = True

        try:
            run_write(lambda progress: import_workbook(content, progress, history), ProgressView(), finished)
        except OperationBusy:
            st.warning(t("Başka bir güncelleme sürüyor. Bitince yeniden deneyin.",
                         "Another update is running. Try again when it finishes."))
            return
        except Exception as error:
            restored = t(" Önceki veriler geri yüklendi.", " The previous data was restored.") if had_database else ""
            reason = t("İçe aktarma tamamlanamadı.", "The import did not finish.")
            if "downloads failed" in str(error):
                reason = t(
                    "Yahoo Finance'ten fiyat indirilemedi. İnternet bağlantınızı ve hisse kodlarını kontrol edip yeniden deneyin.",
                    "Prices could not be downloaded from Yahoo Finance. Check your connection and the tickers, then try again.",
                )
            elif isinstance(error, splits.SplitMismatch):
                reason = t(
                    "Hisse bölünmeleri doğru uygulanamadı, bu yüzden dosya yüklenmedi. Birkaç dakika sonra yeniden deneyin.",
                    "Stock splits were not applied correctly, so the file was not imported. Try again in a few minutes.",
                )
            show_error(reason + restored, error)
            return
        st.rerun()
