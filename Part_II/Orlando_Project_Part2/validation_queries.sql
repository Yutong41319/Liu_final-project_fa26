USE orlando_project;

-- 1. Verify the database and its tables.
SELECT VERSION() AS MySQLVersion;
SELECT DATABASE() AS DatabaseName;
SHOW TABLES;

-- 2. Show admission products and their eligible parks.
SELECT
    p.ProductID,
    p.ProductName,
    t.MaxVisitDays,
    pk.ParkName
FROM Product AS p
JOIN TicketType AS t
    ON t.ProductID = p.ProductID
JOIN TicketTypePark AS tp
    ON tp.ProductID = t.ProductID
JOIN Park AS pk
    ON pk.ParkID = tp.ParkID
ORDER BY p.ProductID, pk.ParkID;

-- 3. Demonstrate that the buyer and ticket holder may differ.
SELECT
    at.TicketID,
    buyer.Fname AS Buyer,
    holder.Fname AS Holder,
    p.ProductName,
    at.ValidFrom,
    at.ValidThrough
FROM AdmissionTicket AS at
JOIN OrderLine AS ol
    ON ol.OrderLineID = at.OrderLineID
JOIN Orders AS o
    ON o.OrderID = ol.OrderID
JOIN Guest AS buyer
    ON buyer.GuestID = o.BuyerGuestID
JOIN Guest AS holder
    ON holder.GuestID = at.HolderGuestID
JOIN Product AS p
    ON p.ProductID = ol.ProductID
ORDER BY at.TicketID;

-- 4. Compare entry events with distinct visit days.
SELECT
    t.TicketID,
    g.Fname AS Holder,
    COUNT(pe.ParkEntryID) AS EntryCount,
    COUNT(DISTINCT DATE(pe.EnteredAt)) AS VisitDaysUsed,
    tt.MaxVisitDays
FROM AdmissionTicket AS t
JOIN Guest AS g
    ON g.GuestID = t.HolderGuestID
JOIN OrderLine AS ol
    ON ol.OrderLineID = t.OrderLineID
JOIN TicketType AS tt
    ON tt.ProductID = ol.ProductID
LEFT JOIN ParkEntry AS pe
    ON pe.TicketID = t.TicketID
GROUP BY t.TicketID, g.Fname, tt.MaxVisitDays
ORDER BY t.TicketID;

-- 5. Evaluate four admission attempts.
-- These SELECT queries do not insert entry records.
WITH Attempts AS (
    SELECT
        'Saturday re-entry' AS Scenario,
        'T01' AS TicketID,
        'PA' AS ParkID,
        CAST('2026-11-14 16:00:00' AS DATETIME) AS AttemptAt
    UNION ALL
    SELECT
        'Wrong park', 'T01', 'PB',
        CAST('2026-11-14 16:00:00' AS DATETIME)
    UNION ALL
    SELECT
        'Sunday third day', 'T01', 'PA',
        CAST('2026-11-15 09:00:00' AS DATETIME)
    UNION ALL
    SELECT
        'Expired ticket', 'T01', 'PA',
        CAST('2026-11-16 09:00:00' AS DATETIME)
)
SELECT
    a.Scenario,
    a.TicketID,
    a.ParkID,
    DATE(a.AttemptAt) AS AttemptDate,
    CASE
        WHEN DATE(a.AttemptAt) NOT BETWEEN t.ValidFrom AND t.ValidThrough
            THEN 'REJECT: outside validity'
        WHEN NOT EXISTS (
            SELECT 1
            FROM TicketTypePark AS tp
            WHERE tp.ProductID = ol.ProductID
              AND tp.ParkID = a.ParkID
        )
            THEN 'REJECT: park not covered'
        WHEN EXISTS (
            SELECT 1
            FROM ParkEntry AS pe
            WHERE pe.TicketID = a.TicketID
              AND DATE(pe.EnteredAt) = DATE(a.AttemptAt)
              AND pe.EnteredAt <= a.AttemptAt
        )
            THEN 'ACCEPT: same visit day'
        WHEN (
            SELECT COUNT(DISTINCT DATE(pe.EnteredAt))
            FROM ParkEntry AS pe
            WHERE pe.TicketID = a.TicketID
              AND pe.EnteredAt <= a.AttemptAt
        ) < tt.MaxVisitDays
            THEN 'ACCEPT: new visit day'
        ELSE 'REJECT: visit days exhausted'
    END AS Decision
FROM Attempts AS a
JOIN AdmissionTicket AS t
    ON t.TicketID = a.TicketID
JOIN OrderLine AS ol
    ON ol.OrderLineID = t.OrderLineID
JOIN TicketType AS tt
    ON tt.ProductID = ol.ProductID
ORDER BY a.AttemptAt, a.ParkID;

-- 6. Evaluate express attraction coverage and previous redemption.
-- Assumes the correct holder, valid pass date, and prior park entry.
-- Accepted attempts are not inserted by this query.
SELECT
    ep.ExpressPassID,
    a.AttractionID,
    a.AttractionName,
    CASE
        WHEN NOT EXISTS (
            SELECT 1
            FROM ExpressPassTypeAttraction AS coverage
            WHERE coverage.ProductID = ol.ProductID
              AND coverage.AttractionID = a.AttractionID
        )
            THEN 'REJECT: attraction not covered'
        WHEN EXISTS (
            SELECT 1
            FROM ExpressRedemption AS er
            WHERE er.ExpressPassID = ep.ExpressPassID
              AND er.AttractionID = a.AttractionID
              AND er.RedeemedAt <= '2026-11-14 11:00:00'
        )
            THEN 'REJECT: already redeemed'
        ELSE 'ACCEPT: first use at attraction'
    END AS Decision
FROM ExpressPass AS ep
JOIN OrderLine AS ol
    ON ol.OrderLineID = ep.OrderLineID
CROSS JOIN Attraction AS a
WHERE ep.ExpressPassID = 'EP01'
  AND a.AttractionID IN ('A01', 'A02', 'A03')
ORDER BY a.AttractionID;

-- 7. Verify feedback record count.
SELECT COUNT(*) AS FeedbackCount
FROM GuestFeedback;

-- 8. Link feedback to guests, attractions, and express usage.
-- No matching redemption does not establish whether a guest rode.
SELECT
    f.FeedbackID,
    g.Fname AS Guest,
    a.AttractionName,
    f.VisitDate,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM ExpressPass AS ep
            JOIN ExpressRedemption AS er
                ON er.ExpressPassID = ep.ExpressPassID
            WHERE ep.HolderGuestID = f.GuestID
              AND er.AttractionID = f.AttractionID
              AND DATE(er.RedeemedAt) = f.VisitDate
        )
            THEN 'Yes'
        ELSE 'No'
    END AS HasExpressRedemption,
    f.ContentURI
FROM GuestFeedback AS f
JOIN Guest AS g
    ON g.GuestID = f.GuestID
JOIN Attraction AS a
    ON a.AttractionID = f.AttractionID
WHERE f.FeedbackID IN ('F001', 'F011')
ORDER BY f.FeedbackID;

-- 9. Inspect feedback table constraints.
SHOW CREATE TABLE GuestFeedback;
