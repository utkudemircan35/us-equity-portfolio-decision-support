"""Excel import. Also the first screen when there is no portfolio yet."""

import gc
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

import database
from frontend import price_check, splits, workbook
from frontend.bootstrap import is_demo
from frontend.components.errors import show_error
from frontend.components.metrics import header, section
from frontend.operations import OperationBusy, import_with_rollback, run_write
from frontend.progress import ProgressView
from frontend.state import flash, show_flash, t
from portfolio_pipeline import run_portfolio_pipeline

def import_workbook(content: bytes, progress, split_history: dict | None = None) -> object:
    """Write the upload to a fixed temporary name, import it, then delete it."""

    def run(path: Path):
        result = run_portfolio_pipeline(excel_path=path, replace_existing=True, progress_callback=progress)
        splits.require_match(split_history or {})
        return result

    # Windows cannot delete a file that the importer still holds open.
    with TemporaryDirectory(prefix="portfolio_import_", ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "portfolio.xlsx"
        path.write_bytes(content)
        try:
            return import_with_rollback(
                lambda: run(path), has_database=Path(database.DATABASE_PATH).exists())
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


def check_upload(upload) -> bool:
    """Warn about leftover examples. Return False when dates would be misread."""

    if upload is None:
        return True
    sheets = workbook.read(BytesIO(upload.getvalue()))
    examples = workbook.leftover_examples(sheets)
    if examples:
        st.warning(t(
            "Dosyada şablonun uydurma örnek satırları duruyor ({}). Silmezseniz portföyünüze eklenirler.",
            "The file still has invented example rows from the template ({}). If you keep them, they join your portfolio.",
        ).format("; ".join(examples)))
    dates = workbook.unclear_dates(sheets)
    if dates:
        show_error(
            t("Bazı tarihlerde gün ile ay karışabilir. Tarihleri yıl-ay-gün olarak yazıp dosyayı yeniden seçin: 2024-06-12.",
              "The day and month are unclear in some dates. Write them as year-month-day and choose the file again: 2024-06-12."),
            "\n".join(dates[:50]),
        )
    return not dates


def column_guide() -> None:
    section(t("Sütunlara ne yazılır?", "What goes in each column?"))
    heading = t("Sekme | Sütun | Ne girilecek?", "Sheet | Column | What to enter")
    rows = [f"| {sheet} | `{column}` | {t(turkish, english)} |" for sheet, column, turkish, english in workbook.GUIDE]
    st.markdown("\n".join([f"| {heading} |", "|---|---|---|", *rows]))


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
    column_guide()
    with right:
        section(
            t("Örnek şablon", "Example template"),
            t("Alış, satış, hediye hisse, para yatırma, çekme, faiz ve temettü için birer örnek satır içerir. "
              "Örnekler uydurmadır; kendi verinizi girmeden önce silin, başlıklar kalsın.",
              "Has example rows for buys, sales, gift shares, deposits, withdrawals, interest and dividends. "
              "The examples are invented; delete them before entering your data and keep the headings."),
        )
        st.download_button(
            t("Örnekli şablonu indir", "Download example template"), workbook.TEMPLATE_PATH.read_bytes(),
            workbook.TEMPLATE_PATH.name)
    with left:
        section(t("Excel dosyası", "Excel file"))
        upload = st.file_uploader(t("Tüm geçmişi içeren .xlsx dosyası", "An .xlsx file with the full history"), type=["xlsx"])
        readable = check_upload(upload)
        confirmed = st.checkbox(t(
            "Dosyanın tüm geçmişi içerdiğini ve mevcut işlemlerin yerine geçeceğini onaylıyorum.",
            "I confirm the file has the full history and will replace the current transactions.",
        ))
        accepted = unverified_notice(upload)
        started = st.button(t("İçe aktar", "Import"), type="primary", disabled=upload is None or not confirmed or not readable)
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
            history, failed = splits.download(workbook.tickers(content))
        known = st.session_state.get("import_unverified") or {"reasons": {}}
        if failed and not (accepted and set(failed) <= set(known["reasons"])):
            st.session_state["import_unverified"] = {"file": upload.file_id, "reasons": failed}
            st.rerun()
        had_database = Path(database.DATABASE_PATH).exists()

        def finished(result) -> None:
            checks = result.stage_results["validation"]
            suspicious, total = price_check.check_portfolio()
            warning = t(
                "{} işlemin {} tanesinde fiyat, o günün kapanışından %20'den fazla sapıyor. Getiri ve kâr/zarar yanıltıcı "
                "olabilir; ayrıntı Health sayfasında.",
                "In {1} of {0} trades the price is more than 20% away from that day's close. Returns and P&L may be "
                "misleading; see the Health page.",
            ).format(total, len(suspicious)) if len(suspicious) else ""
            flash(t(
                "Portföy {:.0f} saniyede yüklendi. {}/{} kontrol geçti.",
                "Portfolio loaded in {:.0f} seconds. {}/{} checks passed.",
            ).format(result.elapsed_seconds, checks["passed_checks"], checks["total_checks"]), warning)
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
            elif "Prices are missing while positions are open" in str(error):
                reason = t(
                    "Açık bir pozisyonun piyasa fiyatı portföy hesabında eksik kaldı. Hangi hisse olduğu teknik ayrıntıda yazıyor.",
                    "An open position has no market price in the portfolio calculation. The technical details name it.",
                )
            elif isinstance(error, splits.SplitMismatch):
                reason = t(
                    "Hisse bölünmeleri doğru uygulanamadı, bu yüzden dosya yüklenmedi. Birkaç dakika sonra yeniden deneyin.",
                    "Stock splits were not applied correctly, so the file was not imported. Try again in a few minutes.",
                )
            show_error(reason + restored, error)
            return
        st.rerun()
