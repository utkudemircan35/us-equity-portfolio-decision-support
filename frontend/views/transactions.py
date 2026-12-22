"""Add, edit and delete source transactions through transaction_service."""

from datetime import date, time

import pandas as pd
import streamlit as st

import transaction_service as service
from frontend.components import tables
from frontend.components.errors import show_error
from frontend.components.metrics import header
from frontend.operations import OperationBusy, run_write
from frontend.progress import ProgressView
from frontend.state import flash, show_flash, t


def apply(operation, message: str) -> None:
    """Run one change with the full refresh; the backend restores the database on failure."""

    try:
        run_write(
            lambda progress: operation(refresh_calculated_data=True, progress_callback=progress),
            ProgressView(), lambda result: flash(message),
        )
    except OperationBusy:
        st.warning(t("Başka bir güncelleme sürüyor. Bitince yeniden deneyin.",
                     "Another update is running. Try again when it finishes."))
        return
    except Exception as error:
        text = t("Değişiklik kaydedilmedi.", "The change was not saved.")
        if "restored" in str(error):
            text += t(" Veritabanı önceki haline döndürüldü.", " The database was restored to its previous state.")
        show_error(text, error)
        return
    st.session_state["transactions_version"] = st.session_state.get("transactions_version", 0) + 1
    st.rerun()


def date_time_inputs(record: dict, prefix: str) -> tuple[str, str | None]:
    left, right = st.columns(2)
    day = left.date_input(
        t("Tarih", "Date"), pd.Timestamp(record["date"]).date() if record else date.today(),
        min_value=date(1970, 1, 1), max_value=date.today(), key=f"{prefix}_date")
    saved = record.get("time")
    clock = right.time_input(
        t("Saat (isteğe bağlı)", "Time (optional)"), time.fromisoformat(saved) if saved else None,
        step=60, key=f"{prefix}_time")
    if clock is None:
        return str(day), None
    # Keep stored seconds: the time widget only edits hours and minutes.
    if saved and clock.replace(second=0) == time.fromisoformat(saved).replace(second=0):
        return str(day), saved
    return str(day), clock.strftime("%H:%M:%S")


def trade_form(record: dict, prefix: str) -> dict:
    left, right = st.columns(2)
    ticker = left.text_input(t("Hisse kodu", "Ticker"), record.get("ticker", ""), key=f"{prefix}_ticker")
    side = right.selectbox(
        t("Yön", "Side"), ["Buy", "Sell"], index=1 if record.get("side") == "Sell" else 0,
        format_func={"Buy": t("Alış", "Buy"), "Sell": t("Satış", "Sell")}.get, key=f"{prefix}_side")
    day, clock = date_time_inputs(record, prefix)
    one, two, three = st.columns(3)
    shares = one.number_input(t("Adet", "Shares"), min_value=0.0, value=record.get("raw_shares", 0.0),
                              format="%.8f", key=f"{prefix}_shares")
    price = two.number_input(t("Fiyat ($)", "Price ($)"), min_value=0.0, value=record.get("raw_price_usd", 0.0),
                             format="%.6f", key=f"{prefix}_price")
    commission = three.number_input(t("Komisyon ($)", "Commission ($)"), min_value=0.0,
                                    value=record.get("commission_usd", 0.0), format="%.4f", key=f"{prefix}_commission")
    gift = st.checkbox(t("Hediye hisse", "Gift"), bool(record.get("is_gift", False)), key=f"{prefix}_gift")
    st.caption(t("Adet ve fiyatı aracı kurumdaki haliyle girin; hisse bölünmesini sistem düzeltir.",
                 "Enter shares and price as your broker reports them; the system adjusts for splits."))
    return dict(date=day, time_value=clock, ticker=ticker, side=side, raw_shares=shares, raw_price_usd=price,
                commission_usd=commission, is_gift=gift)


def cash_form(record: dict, prefix: str) -> dict:
    kinds = {"DEPOSIT": t("Para yatırma", "Deposit"), "WITHDRAWAL": t("Para çekme", "Withdrawal"),
             "INTEREST": t("Faiz", "Interest")}
    left, right = st.columns(2)
    kind = left.selectbox(t("Tür", "Type"), list(kinds), index=list(kinds).index(record.get("type", "DEPOSIT")),
                          format_func=kinds.get, key=f"{prefix}_type")
    amount = right.number_input(t("Tutar ($)", "Amount ($)"), min_value=0.0, value=record.get("amount_usd", 0.0),
                                format="%.4f", key=f"{prefix}_amount",
                                help=t("Çekimlerde de pozitif girin.", "Enter a positive number for withdrawals too."))
    day, clock = date_time_inputs(record, prefix)
    return dict(date=day, time_value=clock, movement_type=kind, amount_usd=amount)


def dividend_form(record: dict, prefix: str) -> dict:
    left, right = st.columns(2)
    ticker = left.text_input(t("Hisse kodu", "Ticker"), record.get("ticker", ""), key=f"{prefix}_ticker")
    amount = right.number_input(t("Net temettü ($)", "Net dividend ($)"), min_value=0.0,
                                value=record.get("net_dividend_usd", 0.0), format="%.4f", key=f"{prefix}_amount")
    day, clock = date_time_inputs(record, prefix)
    return dict(date=day, time_value=clock, ticker=ticker, net_dividend_usd=amount)


def kinds() -> dict:
    when = [("date", t("Tarih", "Date"), "date"), ("time", t("Saat", "Time"), "text")]
    return {
        "trade": dict(
            label=t("Alım satım", "Trades"), id="trade_id", form=trade_form, rows=service.list_trades,
            get=service.get_trade, add=service.add_trade, edit=service.edit_trade, delete=service.delete_trade,
            columns=[("trade_id", "ID", "int"), *when, ("ticker", t("Hisse", "Ticker"), "text"),
                     ("side", t("Yön", "Side"), "text"), ("raw_shares", t("Adet", "Shares"), "shares"),
                     ("raw_price_usd", t("Fiyat", "Price"), "price"), ("commission_usd", t("Komisyon", "Commission"), "usd"),
                     ("split_factor", t("Bölünme çarpanı", "Split factor"), "shares"),
                     ("shares", t("Düzeltilmiş adet", "Adjusted shares"), "shares"),
                     ("price_usd", t("Düzeltilmiş fiyat", "Adjusted price"), "price"),
                     ("net_flow_usd", t("Nakit etkisi", "Cash flow"), "usd_signed"),
                     ("cumulative_shares", t("Kalan adet", "Shares held"), "shares")],
        ),
        "cash": dict(
            label=t("Nakit hareketleri", "Cash movements"), id="cash_id", form=cash_form, rows=service.list_cash_movements,
            get=service.get_cash_movement, add=service.add_cash_movement, edit=service.edit_cash_movement,
            delete=service.delete_cash_movement,
            columns=[("cash_id", "ID", "int"), *when, ("type", t("Tür", "Type"), "text"),
                     ("amount_usd", t("Tutar", "Amount"), "usd")],
        ),
        "dividend": dict(
            label=t("Temettüler", "Dividends"), id="dividend_id", form=dividend_form, rows=service.list_dividends,
            get=service.get_dividend, add=service.add_dividend, edit=service.edit_dividend, delete=service.delete_dividend,
            columns=[("dividend_id", "ID", "int"), *when, ("ticker", t("Hisse", "Ticker"), "text"),
                     ("net_dividend_usd", t("Net temettü", "Net dividend"), "usd")],
        ),
    }


def render() -> None:
    header("Transactions", t("Her değişiklik portföyü baştan hesaplar", "Every change recalculates the portfolio"))
    show_flash()
    options = kinds()
    name = st.segmented_control(
        t("Kayıt türü", "Record type"), list(options), format_func=lambda k: options[k]["label"],
        default="trade", key="transactions_kind", label_visibility="collapsed", required=True)
    kind = options[name]
    version = st.session_state.get("transactions_version", 0)

    rows = kind["rows"]()
    if not rows.empty:
        rows = rows.iloc[::-1].reset_index(drop=True)
    selection = tables.show(rows, kind["columns"], height=360, on_select="rerun", selection_mode="single-row",
                            key=f"table_{name}_{version}")
    picked = selection.selection.rows if selection is not None else []
    record = kind["get"](int(rows.iloc[picked[0]][kind["id"]])) if picked else {}
    record_id = int(record[kind["id"]]) if record else None
    prefix = f"{name}_{record_id or 'new'}_{version}"

    if not record:
        st.caption(t("Düzenlemek veya silmek için tablodan bir satır seçin.", "Select a row to edit or delete it."))
    with st.form(prefix, border=True):
        st.markdown("**" + (t("Kaydı düzenle", "Edit record") + f" #{record_id}" if record
                            else t("Yeni kayıt", "New record")) + "**")
        values = kind["form"](record, prefix)
        saved = st.form_submit_button(t("Kaydet", "Save"), type="primary")
    if saved:
        if record:
            apply(lambda **o: kind["edit"](record_id, **values, **o),
                  t("Kayıt #{} güncellendi.", "Record #{} updated.").format(record_id))
        else:
            apply(lambda **o: kind["add"](**values, **o), t("Kayıt eklendi.", "Record added."))
    if record:
        sure = st.checkbox(t("Kayıt #{} silinsin", "Delete record #{}").format(record_id), key=f"{prefix}_sure")
        if st.button(t("Sil", "Delete"), disabled=not sure, key=f"{prefix}_delete"):
            apply(lambda **o: kind["delete"](record_id, **o),
                  t("Kayıt #{} silindi.", "Record #{} deleted.").format(record_id))
