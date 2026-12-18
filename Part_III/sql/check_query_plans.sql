USE orlando_project;

-- Inspect the plan for ticket entry lookup.
EXPLAIN
SELECT ParkEntryID, EnteredAt
FROM ParkEntry
WHERE TicketID = 'T01'
  AND EnteredAt >= '2026-11-14 00:00:00'
  AND EnteredAt <  '2026-11-15 00:00:00'
ORDER BY EnteredAt;

-- Inspect the plan for attraction feedback lookup.
EXPLAIN
SELECT FeedbackID, VisitDate
FROM GuestFeedback
WHERE AttractionID = 'A01'
  AND VisitDate >= '2026-11-14'
  AND VisitDate <  '2026-11-15'
ORDER BY VisitDate;
