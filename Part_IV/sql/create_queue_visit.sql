USE orlando_p4;

CREATE TABLE IF NOT EXISTS QueueVisit (
    QueueVisitID VARCHAR(36) PRIMARY KEY,
    TicketID VARCHAR(10) NOT NULL,
    AttractionID VARCHAR(10) NOT NULL,
    QueueType VARCHAR(10) NOT NULL,
    ExpressPassID VARCHAR(10) NULL,
    JoinedAt DATETIME NOT NULL,
    BoardedAt DATETIME NULL,
    LeftAt DATETIME NULL,
    DataSource VARCHAR(20) NOT NULL DEFAULT 'SIMULATED',

    CONSTRAINT fk_queue_ticket
        FOREIGN KEY (TicketID)
        REFERENCES AdmissionTicket(TicketID),

    CONSTRAINT fk_queue_attraction
        FOREIGN KEY (AttractionID)
        REFERENCES Attraction(AttractionID),

    CONSTRAINT fk_queue_express
        FOREIGN KEY (ExpressPassID)
        REFERENCES ExpressPass(ExpressPassID),

    CONSTRAINT chk_queue_type
        CHECK (QueueType IN ('REGULAR', 'EXPRESS')),

    CONSTRAINT chk_queue_pass
        CHECK (
            (QueueType = 'REGULAR' AND ExpressPassID IS NULL)
            OR
            (QueueType = 'EXPRESS' AND ExpressPassID IS NOT NULL)
        ),

    CONSTRAINT chk_queue_boarded_time
        CHECK (BoardedAt IS NULL OR BoardedAt >= JoinedAt),

    CONSTRAINT chk_queue_left_time
        CHECK (LeftAt IS NULL OR LeftAt >= JoinedAt),

    CONSTRAINT chk_queue_one_outcome
        CHECK (BoardedAt IS NULL OR LeftAt IS NULL),

    INDEX idx_queue_attraction_time
        (AttractionID, JoinedAt),

    INDEX idx_queue_ticket_time
        (TicketID, JoinedAt)
) ENGINE=InnoDB;

SHOW CREATE TABLE QueueVisit;
