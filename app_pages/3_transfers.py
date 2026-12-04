"""Portal 3: temporary inter-lab transfers."""

import datetime

import streamlit as st

from auth import is_logged_in
from config import ASSISTANT_PROFILE, TARGET_LABS
from db import dispatch_transfer, load_stock, load_transfers, receive_transfer

st.title("Temporary inter-lab transfers")
st.caption("Track components temporarily loaned to or shared with other research labs.")

tab_view, tab_dispatch = st.tabs(
    ["Active and completed transfers", "Dispatch items to another lab"],
    on_change="rerun",
)

if tab_view.open:
    with tab_view:
        transfers = load_transfers()
        if transfers.empty:
            st.info("No inter-lab transfer records found.")
        else:
            st.dataframe(transfers, hide_index=True, key="transfers_view")

if tab_dispatch.open:
    with tab_dispatch:
        if not is_logged_in("ASSISTANT"):
            st.warning(
                "Only the lab assistant can dispatch transfers. "
                "Log in through the lab assistant portal."
            )
        else:
            available = load_stock()
            available = available[available["balance"] > 0].sort_values("description")
            if available.empty:
                st.warning("No components currently available for transfer.")
            else:
                with st.form("transfer_form"):
                    chosen = st.selectbox("Hardware component", available["description"].tolist())
                    max_qty = int(
                        available[available["description"] == chosen]["balance"].iloc[0]
                    )
                    qty = st.number_input(
                        f"Quantity (max: {max_qty})",
                        min_value=1,
                        max_value=max_qty,
                        value=1,
                    )
                    target_lab = st.selectbox("Destination laboratory", TARGET_LABS)
                    person = st.text_input("Recipient staff / faculty")
                    phone = st.text_input("Recipient contact number")
                    due = st.date_input(
                        "Expected return due date", min_value=datetime.date.today()
                    )
                    submitted = st.form_submit_button(
                        "Confirm and dispatch", icon=":material/local_shipping:", width="stretch"
                    )

                    if submitted:
                        if not person.strip():
                            st.error("Please enter a recipient name.")
                        else:
                            ok, message = dispatch_transfer(
                                description=chosen,
                                qty=int(qty),
                                target_lab=target_lab,
                                contact_person=person.strip(),
                                contact_phone=phone.strip(),
                                due_date=str(due),
                                actor=ASSISTANT_PROFILE["name"],
                            )
                            if not ok:
                                st.error(message)
                            else:
                                st.success(f"Dispatched {qty}x {chosen} to {target_lab}.")
                                st.rerun()

        active = load_transfers("DISPATCHED")
        if not active.empty:
            st.markdown("#### Check in returned transfers")
            for _, transfer in active.iterrows():
                transfer_id = int(transfer["transfer_id"])
                with st.expander(
                    f"Transfer #{transfer_id}: {transfer['description']} "
                    f"(x{transfer['quantity']}) at {transfer['target_lab']}"
                ):
                    st.caption(f"Dispatched: {transfer['dispatch_date']}")
                    damage = st.number_input(
                        "Damaged qty on return",
                        min_value=0,
                        max_value=int(transfer["quantity"]),
                        value=0,
                        key=f"trf_damage_{transfer_id}",
                    )
                    if st.button(
                        f"Confirm received back #{transfer_id}",
                        key=f"close_trf_{transfer_id}",
                        width="stretch",
                    ):
                        ok, message = receive_transfer(transfer_id, damage)
                        if not ok:
                            st.error(message)
                        else:
                            st.success(f"Transfer #{transfer_id} received back.")
                            st.rerun()
