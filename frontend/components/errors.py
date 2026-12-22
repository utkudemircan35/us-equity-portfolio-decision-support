"""One way to show a failure: plain sentence first, original text on demand."""

import streamlit as st

from frontend.state import t


def show_error(message: str, error: BaseException | str | None = None) -> None:
    st.error(message, icon=":material/error:")
    if error:
        with st.expander(t("Teknik ayrıntı", "Technical details")):
            st.code(str(error), language=None, wrap_lines=True)


def analysis_error(error: Exception) -> None:
    """Explain a failed risk, optimization or rebalancing run."""

    text = str(error)
    if any(word in text for word in ("^TNX", "Treasury", "risk-free", "Failed to perform")):
        message = t(
            "Risksiz faiz oranı Yahoo Finance'ten alınamadı. Oranı elle girip yeniden çalıştırın.",
            "The risk-free rate could not be downloaded from Yahoo Finance. Enter it manually and run again.",
        )
    elif isinstance(error, ValueError):
        message = t(
            "Bu ayarlarla hesaplanamadı. Ayarları değiştirip yeniden deneyin.",
            "These settings cannot be calculated. Change them and try again.",
        )
    else:
        message = t("Hesaplama tamamlanamadı.", "The calculation did not finish.")
    show_error(message, error)
