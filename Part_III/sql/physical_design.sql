-- Part III: physical design changes.
-- Run once on the original Part II database.
-- If these indexes already exist, do not rerun CREATE INDEX.

USE orlando_project;

-- Support ticket-specific entry lookups over a time range.
CREATE INDEX idx_entry_ticket_time
ON ParkEntry (TicketID, EnteredAt);

-- Support attraction-specific feedback lookups over a date range.
CREATE INDEX idx_feedback_attraction_date
ON GuestFeedback (AttractionID, VisitDate);

-- Refresh statistics used by the query optimizer.
ANALYZE TABLE ParkEntry, GuestFeedback;

-- Inspect the resulting indexes.
SHOW INDEX FROM ParkEntry;
SHOW INDEX FROM GuestFeedback;
