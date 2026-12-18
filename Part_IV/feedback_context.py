"""Optional visit-level feedback context; never infer a unique queue event."""
from datetime import date
from uuid import uuid4

import pandas as pd
import streamlit as st
from sqlalchemy import String, Date, ForeignKey, Table, MetaData, select
from sqlalchemy.orm import Mapped, mapped_column, Session

from feedback_page import Base, FeedbackDocument, local_now


class FeedbackContext(Base):
    __tablename__ = "FeedbackContext"
    DocumentID: Mapped[str] = mapped_column(ForeignKey("FeedbackDocument.DocumentID"), primary_key=True)
    GuestID: Mapped[str | None] = mapped_column(String(10), nullable=True)
    TicketID: Mapped[str | None] = mapped_column(String(10), nullable=True)
    OrderID: Mapped[str | None] = mapped_column(String(10), nullable=True)
    AttractionID: Mapped[str | None] = mapped_column(String(10), nullable=True)
    VisitDate: Mapped[date | None] = mapped_column(Date, nullable=True)
    Scope: Mapped[str] = mapped_column(String(20))
    ContextSource: Mapped[str] = mapped_column(String(40))


def lookup_tables(bind):
    metadata = MetaData()
    return {name: Table(name, metadata, autoload_with=bind) for name in
            ["Guest", "AdmissionTicket", "Orders", "OrderLine", "Attraction", "QueueVisit", "GuestFeedback"]}


def resolved_context(session):
    """Return known context only; retain distinctions between metadata sources."""
    tables = lookup_tables(session.connection())
    contexts = {row.DocumentID: row for row in session.scalars(select(FeedbackContext))}
    tickets = {row.TicketID: row for row in session.execute(select(tables['AdmissionTicket'])).mappings()}
    lines = {row.OrderLineID: row for row in session.execute(select(tables['OrderLine'])).mappings()}
    queues = {row.QueueVisitID: row for row in session.execute(select(tables['QueueVisit'])).mappings()}
    originals = {row.FeedbackID: row for row in session.execute(select(tables['GuestFeedback'])).mappings()}
    result = {}
    for document in session.scalars(select(FeedbackDocument)):
        context = contexts.get(document.DocumentID)
        queue = queues.get(document.QueueVisitID)
        original = originals.get(document.OriginalFeedbackID)
        item = {key: None for key in ['GuestID','TicketID','OrderID','AttractionID','VisitDate']}
        item.update(Scope='UNSPECIFIED', ContextSource='Unknown', SubmittedAt=document.CreatedAt.isoformat())
        if context is not None:
            for key in ['GuestID','TicketID','OrderID','AttractionID','VisitDate','Scope','ContextSource']:
                value = getattr(context, key)
                item[key] = str(value) if key == 'VisitDate' and value is not None else value
        elif queue is not None:
            ticket = tickets[queue.TicketID]
            item.update(GuestID=ticket.HolderGuestID, TicketID=queue.TicketID,
                        OrderID=lines[ticket.OrderLineID].OrderID,
                        AttractionID=queue.AttractionID, VisitDate=str(queue.JoinedAt.date()),
                        Scope='ATTRACTION', ContextSource='Legacy explicit queue link')
        elif original is not None:
            item.update(GuestID=original.GuestID, AttractionID=original.AttractionID,
                        VisitDate=str(original.VisitDate), Scope='ATTRACTION',
                        ContextSource='Part II stored metadata', SubmittedAt=original.SubmittedAt.isoformat())
        result[document.DocumentID] = item
    return result


def enrich_snapshot(session, records):
    context = resolved_context(session)
    for record in records:
        record['VisitContext'] = context[record['DocumentID']]
    return records


def validate_context(ticket, visit_date, attraction, scope):
    if visit_date is not None and visit_date > local_now().date():
        raise ValueError('Visit date cannot be in the future.')
    if ticket is not None and visit_date is not None:
        if not ticket['ValidFrom'] <= visit_date <= ticket['ValidThrough']:
            raise ValueError('Visit date is outside this admission ticket validity.')
    if scope == 'ATTRACTION' and not attraction:
        raise ValueError('Choose the attraction, or select Whole visit / unspecified.')


def render_visit_feedback(engine, tables, dataframe):
    st.subheader('Feedback')
    st.caption('Synthetic demonstration. Feedback may describe a whole day and be submitted later. No individual queue visit is required.')
    t = lookup_tables(engine)
    with engine.connect() as connection:
        guests = {row.GuestID: row for row in connection.execute(select(t['Guest'])).mappings()}
        tickets = {row.TicketID: dict(row) for row in connection.execute(select(t['AdmissionTicket'])).mappings()}
        orders = [row.OrderID for row in connection.execute(select(t['Orders'].c.OrderID))]
        lines = {row.OrderLineID: row.OrderID for row in connection.execute(select(t['OrderLine'])).mappings()}
        attractions = {row.AttractionID: row.AttractionName for row in connection.execute(select(t['Attraction'])).mappings()}

    st.markdown('#### Record demonstration feedback')
    ticket_id = st.selectbox('Admission ticket (optional)', ['']+list(tickets),
        format_func=lambda value: 'Not provided' if not value else f"{value} — {guests[tickets[value]['HolderGuestID']].Fname}")
    if ticket_id:
        ticket = tickets[ticket_id]
        guest_id, order_id = ticket['HolderGuestID'], lines[ticket['OrderLineID']]
        st.caption(f'Ticket holder: {guest_id}. Purchase order: {order_id}. This does not identify one queue visit.')
    else:
        ticket = None
        guest_id = st.selectbox('Guest (optional)', ['']+list(guests),
            format_func=lambda value: 'Not provided' if not value else f'{value} — {guests[value].Fname} {guests[value].Lname}') or None
        order_id = st.selectbox('Order (optional)', ['']+orders,
            format_func=lambda value: value or 'Not provided') or None
        st.caption('An order may include several visitors. An order link alone does not identify who queued.')
    known_date = st.checkbox('Visit date is known', value=True)
    visit_date = st.date_input('Visit date (not submission date)', value=date(2026,11,14), disabled=not known_date) if known_date else None
    scope = st.radio('Feedback scope', ['Whole visit / unspecified', 'Specific attraction'])
    attraction_id = st.selectbox('Attraction', list(attractions),
        format_func=lambda value: f'{value} — {attractions[value]}') if scope == 'Specific attraction' else None
    scope_code = 'ATTRACTION' if attraction_id else 'WHOLE_VISIT'

    with st.form('visit_level_feedback', clear_on_submit=True):
        body = st.text_area('Feedback text', max_chars=5000,
            help='English text for the existing TF-IDF model. This can describe the whole day or one attraction.')
        submitted = st.form_submit_button('Save feedback')
    if submitted:
        try:
            if not body.strip():
                raise ValueError('Enter feedback text.')
            validate_context(ticket, visit_date, attraction_id, scope_code)
            document_id, now = str(uuid4()), local_now()
            with Session(engine) as session, session.begin():
                session.add(FeedbackDocument(DocumentID=document_id, OriginalFeedbackID=None,
                    QueueVisitID=None, Body=body.strip(), Source='Part IV synthetic visit feedback',
                    CreatedAt=now, UpdatedAt=now))
                session.flush()
                session.add(FeedbackContext(DocumentID=document_id, GuestID=guest_id,
                    TicketID=ticket_id or None, OrderID=order_id, AttractionID=attraction_id,
                    VisitDate=visit_date, Scope=scope_code, ContextSource='Submitted visit context'))
            st.success('Feedback saved without requiring a queue-visit link. The running worker will detect the change.')
        except ValueError as error:
            st.error(str(error))
        except Exception:
            st.error('Unable to save feedback; transaction rolled back.')

    st.markdown('#### Saved feedback and association basis')
    with Session(engine) as session:
        context = resolved_context(session)
        documents = list(session.scalars(select(FeedbackDocument).order_by(FeedbackDocument.CreatedAt.desc(), FeedbackDocument.DocumentID)))
    rows = []
    for document in documents:
        item = context[document.DocumentID]
        rows.append({'DocumentID':document.DocumentID, 'Source':document.Source,
            'GuestID':item['GuestID'], 'TicketID':item['TicketID'], 'OrderID':item['OrderID'],
            'VisitDate':item['VisitDate'], 'SubmittedAt':item['SubmittedAt'],
            'Scope':item['Scope'], 'Attraction':attractions.get(item['AttractionID']),
            'AssociationBasis':item['ContextSource'], 'Text':document.Body})
    st.metric('Feedback documents', len(rows))
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption('Visit context is background, not proof that a comment refers to any one queue. Unknown context stays blank. Earlier model/task snapshots remain unchanged.')
