-- MySQL dump 10.13  Distrib 8.4.13, for macos14.6 (arm64)
--
-- Host: localhost    Database: orlando_project
-- ------------------------------------------------------
-- Server version	8.4.13

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Current Database: `orlando_project`
--

CREATE DATABASE /*!32312 IF NOT EXISTS*/ `orlando_project` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;

USE `orlando_project`;

--
-- Table structure for table `AdmissionTicket`
--

DROP TABLE IF EXISTS `AdmissionTicket`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `AdmissionTicket` (
  `TicketID` varchar(10) NOT NULL,
  `OrderLineID` varchar(10) NOT NULL,
  `HolderGuestID` varchar(10) NOT NULL,
  `ValidFrom` date NOT NULL,
  `ValidThrough` date NOT NULL,
  PRIMARY KEY (`TicketID`),
  KEY `fk_ticket_orderline` (`OrderLineID`),
  KEY `fk_ticket_holder` (`HolderGuestID`),
  CONSTRAINT `fk_ticket_holder` FOREIGN KEY (`HolderGuestID`) REFERENCES `Guest` (`GuestID`),
  CONSTRAINT `fk_ticket_orderline` FOREIGN KEY (`OrderLineID`) REFERENCES `OrderLine` (`OrderLineID`),
  CONSTRAINT `chk_ticket_dates` CHECK ((`ValidThrough` >= `ValidFrom`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `AdmissionTicket`
--

LOCK TABLES `AdmissionTicket` WRITE;
/*!40000 ALTER TABLE `AdmissionTicket` DISABLE KEYS */;
INSERT INTO `AdmissionTicket` VALUES ('T01','L01','G01','2026-11-13','2026-11-15'),('T02','L01','G02','2026-11-13','2026-11-15');
/*!40000 ALTER TABLE `AdmissionTicket` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Attraction`
--

DROP TABLE IF EXISTS `Attraction`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Attraction` (
  `AttractionID` varchar(10) NOT NULL,
  `ParkID` varchar(10) NOT NULL,
  `AttractionName` varchar(100) NOT NULL,
  PRIMARY KEY (`AttractionID`),
  KEY `fk_attraction_park` (`ParkID`),
  CONSTRAINT `fk_attraction_park` FOREIGN KEY (`ParkID`) REFERENCES `Park` (`ParkID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Attraction`
--

LOCK TABLES `Attraction` WRITE;
/*!40000 ALTER TABLE `Attraction` DISABLE KEYS */;
INSERT INTO `Attraction` VALUES ('A01','PA','Sky Coaster'),('A02','PA','River Adventure'),('A03','PA','Castle Journey'),('A04','PB','Space Flight'),('A05','PB','Ocean Explorer'),('A06','PB','Jungle Ride');
/*!40000 ALTER TABLE `Attraction` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `ExpressPass`
--

DROP TABLE IF EXISTS `ExpressPass`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ExpressPass` (
  `ExpressPassID` varchar(10) NOT NULL,
  `OrderLineID` varchar(10) NOT NULL,
  `HolderGuestID` varchar(10) NOT NULL,
  `ValidDate` date NOT NULL,
  PRIMARY KEY (`ExpressPassID`),
  KEY `fk_express_orderline` (`OrderLineID`),
  KEY `fk_express_holder` (`HolderGuestID`),
  CONSTRAINT `fk_express_holder` FOREIGN KEY (`HolderGuestID`) REFERENCES `Guest` (`GuestID`),
  CONSTRAINT `fk_express_orderline` FOREIGN KEY (`OrderLineID`) REFERENCES `OrderLine` (`OrderLineID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ExpressPass`
--

LOCK TABLES `ExpressPass` WRITE;
/*!40000 ALTER TABLE `ExpressPass` DISABLE KEYS */;
INSERT INTO `ExpressPass` VALUES ('EP01','L02','G01','2026-11-14');
/*!40000 ALTER TABLE `ExpressPass` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `ExpressPassType`
--

DROP TABLE IF EXISTS `ExpressPassType`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ExpressPassType` (
  `ProductID` varchar(10) NOT NULL,
  PRIMARY KEY (`ProductID`),
  CONSTRAINT `fk_expresstype_product` FOREIGN KEY (`ProductID`) REFERENCES `Product` (`ProductID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ExpressPassType`
--

LOCK TABLES `ExpressPassType` WRITE;
/*!40000 ALTER TABLE `ExpressPassType` DISABLE KEYS */;
INSERT INTO `ExpressPassType` VALUES ('P03'),('P04');
/*!40000 ALTER TABLE `ExpressPassType` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `ExpressPassTypeAttraction`
--

DROP TABLE IF EXISTS `ExpressPassTypeAttraction`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ExpressPassTypeAttraction` (
  `ProductID` varchar(10) NOT NULL,
  `AttractionID` varchar(10) NOT NULL,
  PRIMARY KEY (`ProductID`,`AttractionID`),
  KEY `fk_expresscoverage_attraction` (`AttractionID`),
  CONSTRAINT `fk_expresscoverage_attraction` FOREIGN KEY (`AttractionID`) REFERENCES `Attraction` (`AttractionID`),
  CONSTRAINT `fk_expresscoverage_type` FOREIGN KEY (`ProductID`) REFERENCES `ExpressPassType` (`ProductID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ExpressPassTypeAttraction`
--

LOCK TABLES `ExpressPassTypeAttraction` WRITE;
/*!40000 ALTER TABLE `ExpressPassTypeAttraction` DISABLE KEYS */;
INSERT INTO `ExpressPassTypeAttraction` VALUES ('P03','A01'),('P03','A02'),('P04','A04'),('P04','A05');
/*!40000 ALTER TABLE `ExpressPassTypeAttraction` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `ExpressRedemption`
--

DROP TABLE IF EXISTS `ExpressRedemption`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ExpressRedemption` (
  `RedemptionID` varchar(10) NOT NULL,
  `ExpressPassID` varchar(10) NOT NULL,
  `AttractionID` varchar(10) NOT NULL,
  `RedeemedAt` datetime NOT NULL,
  PRIMARY KEY (`RedemptionID`),
  UNIQUE KEY `uq_express_attraction` (`ExpressPassID`,`AttractionID`),
  KEY `fk_redemption_attraction` (`AttractionID`),
  CONSTRAINT `fk_redemption_attraction` FOREIGN KEY (`AttractionID`) REFERENCES `Attraction` (`AttractionID`),
  CONSTRAINT `fk_redemption_pass` FOREIGN KEY (`ExpressPassID`) REFERENCES `ExpressPass` (`ExpressPassID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ExpressRedemption`
--

LOCK TABLES `ExpressRedemption` WRITE;
/*!40000 ALTER TABLE `ExpressRedemption` DISABLE KEYS */;
INSERT INTO `ExpressRedemption` VALUES ('R01','EP01','A01','2026-11-14 10:00:00');
/*!40000 ALTER TABLE `ExpressRedemption` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Guest`
--

DROP TABLE IF EXISTS `Guest`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Guest` (
  `GuestID` varchar(10) NOT NULL,
  `Fname` varchar(50) NOT NULL,
  `Lname` varchar(50) NOT NULL,
  `Email` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`GuestID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Guest`
--

LOCK TABLES `Guest` WRITE;
/*!40000 ALTER TABLE `Guest` DISABLE KEYS */;
INSERT INTO `Guest` VALUES ('G01','Ava','Chen','ava@example.com'),('G02','Mia','Lin','mia@example.com'),('G03','Emma','Wang','emma@example.com'),('G04','Noah','Zhang','noah@example.com'),('G05','Olivia','Li','olivia@example.com'),('G06','Liam','Wu','liam@example.com'),('G07','Sophia','Zhao','sophia@example.com'),('G08','James','Liu','james@example.com'),('G09','Isabella','Sun','isabella@example.com'),('G10','Lucas','Zhou','lucas@example.com');
/*!40000 ALTER TABLE `Guest` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `GuestFeedback`
--

DROP TABLE IF EXISTS `GuestFeedback`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `GuestFeedback` (
  `FeedbackID` varchar(10) NOT NULL,
  `GuestID` varchar(10) NOT NULL,
  `AttractionID` varchar(10) NOT NULL,
  `VisitDate` date NOT NULL,
  `SubmittedAt` datetime NOT NULL,
  `ContentURI` varchar(2048) NOT NULL,
  PRIMARY KEY (`FeedbackID`),
  KEY `fk_feedback_guest` (`GuestID`),
  KEY `idx_feedback_attraction_date` (`AttractionID`,`VisitDate`),
  CONSTRAINT `fk_feedback_attraction` FOREIGN KEY (`AttractionID`) REFERENCES `Attraction` (`AttractionID`),
  CONSTRAINT `fk_feedback_guest` FOREIGN KEY (`GuestID`) REFERENCES `Guest` (`GuestID`),
  CONSTRAINT `chk_feedback_dates` CHECK ((cast(`SubmittedAt` as date) >= `VisitDate`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `GuestFeedback`
--

LOCK TABLES `GuestFeedback` WRITE;
/*!40000 ALTER TABLE `GuestFeedback` DISABLE KEYS */;
INSERT INTO `GuestFeedback` VALUES ('F001','G01','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F001.txt'),('F002','G02','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F002.txt'),('F003','G03','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F003.txt'),('F004','G04','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F004.txt'),('F005','G05','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F005.txt'),('F006','G06','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F006.txt'),('F007','G07','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F007.txt'),('F008','G08','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F008.txt'),('F009','G09','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F009.txt'),('F010','G10','A01','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F010.txt'),('F011','G01','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F011.txt'),('F012','G02','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F012.txt'),('F013','G03','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F013.txt'),('F014','G04','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F014.txt'),('F015','G05','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F015.txt'),('F016','G06','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F016.txt'),('F017','G07','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F017.txt'),('F018','G08','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F018.txt'),('F019','G09','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F019.txt'),('F020','G10','A02','2026-11-14','2026-11-15 10:00:00','https://taliaorlandodata26.blob.core.windows.net/orlando-datalake/raw/feedback/F020.txt');
/*!40000 ALTER TABLE `GuestFeedback` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `OrderLine`
--

DROP TABLE IF EXISTS `OrderLine`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `OrderLine` (
  `OrderLineID` varchar(10) NOT NULL,
  `OrderID` varchar(10) NOT NULL,
  `ProductID` varchar(10) NOT NULL,
  `Quantity` int NOT NULL,
  `UnitPrice` decimal(10,2) NOT NULL,
  PRIMARY KEY (`OrderLineID`),
  KEY `fk_orderline_order` (`OrderID`),
  KEY `fk_orderline_product` (`ProductID`),
  CONSTRAINT `fk_orderline_order` FOREIGN KEY (`OrderID`) REFERENCES `Orders` (`OrderID`),
  CONSTRAINT `fk_orderline_product` FOREIGN KEY (`ProductID`) REFERENCES `Product` (`ProductID`),
  CONSTRAINT `chk_orderline_price` CHECK ((`UnitPrice` >= 0)),
  CONSTRAINT `chk_orderline_quantity` CHECK ((`Quantity` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `OrderLine`
--

LOCK TABLES `OrderLine` WRITE;
/*!40000 ALTER TABLE `OrderLine` DISABLE KEYS */;
INSERT INTO `OrderLine` VALUES ('L01','O01','P01',2,200.00),('L02','O02','P03',1,100.00);
/*!40000 ALTER TABLE `OrderLine` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Orders`
--

DROP TABLE IF EXISTS `Orders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Orders` (
  `OrderID` varchar(10) NOT NULL,
  `BuyerGuestID` varchar(10) NOT NULL,
  `OrderAt` datetime NOT NULL,
  PRIMARY KEY (`OrderID`),
  KEY `fk_orders_guest` (`BuyerGuestID`),
  CONSTRAINT `fk_orders_guest` FOREIGN KEY (`BuyerGuestID`) REFERENCES `Guest` (`GuestID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Orders`
--

LOCK TABLES `Orders` WRITE;
/*!40000 ALTER TABLE `Orders` DISABLE KEYS */;
INSERT INTO `Orders` VALUES ('O01','G01','2026-11-10 18:00:00'),('O02','G01','2026-11-12 20:00:00');
/*!40000 ALTER TABLE `Orders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Park`
--

DROP TABLE IF EXISTS `Park`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Park` (
  `ParkID` varchar(10) NOT NULL,
  `ParkName` varchar(100) NOT NULL,
  PRIMARY KEY (`ParkID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Park`
--

LOCK TABLES `Park` WRITE;
/*!40000 ALTER TABLE `Park` DISABLE KEYS */;
INSERT INTO `Park` VALUES ('PA','Park A'),('PB','Park B');
/*!40000 ALTER TABLE `Park` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `ParkEntry`
--

DROP TABLE IF EXISTS `ParkEntry`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ParkEntry` (
  `ParkEntryID` varchar(10) NOT NULL,
  `TicketID` varchar(10) NOT NULL,
  `ParkID` varchar(10) NOT NULL,
  `EnteredAt` datetime NOT NULL,
  PRIMARY KEY (`ParkEntryID`),
  KEY `fk_entry_park` (`ParkID`),
  KEY `idx_entry_ticket_time` (`TicketID`,`EnteredAt`),
  CONSTRAINT `fk_entry_park` FOREIGN KEY (`ParkID`) REFERENCES `Park` (`ParkID`),
  CONSTRAINT `fk_entry_ticket` FOREIGN KEY (`TicketID`) REFERENCES `AdmissionTicket` (`TicketID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ParkEntry`
--

LOCK TABLES `ParkEntry` WRITE;
/*!40000 ALTER TABLE `ParkEntry` DISABLE KEYS */;
INSERT INTO `ParkEntry` VALUES ('PE01','T01','PA','2026-11-13 09:00:00'),('PE02','T02','PA','2026-11-13 09:01:00'),('PE03','T01','PA','2026-11-14 09:00:00'),('PE04','T02','PA','2026-11-14 09:01:00'),('PE05','T01','PA','2026-11-14 15:00:00'),('PE06','T02','PA','2026-11-14 15:01:00');
/*!40000 ALTER TABLE `ParkEntry` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Payment`
--

DROP TABLE IF EXISTS `Payment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Payment` (
  `PaymentID` varchar(10) NOT NULL,
  `OrderID` varchar(10) NOT NULL,
  `Amount` decimal(10,2) NOT NULL,
  `PaymentMethod` varchar(30) NOT NULL,
  `PaidAt` datetime NOT NULL,
  PRIMARY KEY (`PaymentID`),
  UNIQUE KEY `uq_payment_order` (`OrderID`),
  CONSTRAINT `fk_payment_order` FOREIGN KEY (`OrderID`) REFERENCES `Orders` (`OrderID`),
  CONSTRAINT `chk_payment_amount` CHECK ((`Amount` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Payment`
--

LOCK TABLES `Payment` WRITE;
/*!40000 ALTER TABLE `Payment` DISABLE KEYS */;
INSERT INTO `Payment` VALUES ('PAY01','O01',400.00,'Card','2026-11-10 18:01:00'),('PAY02','O02',100.00,'Card','2026-11-12 20:01:00');
/*!40000 ALTER TABLE `Payment` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Product`
--

DROP TABLE IF EXISTS `Product`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Product` (
  `ProductID` varchar(10) NOT NULL,
  `ProductName` varchar(100) NOT NULL,
  PRIMARY KEY (`ProductID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Product`
--

LOCK TABLES `Product` WRITE;
/*!40000 ALTER TABLE `Product` DISABLE KEYS */;
INSERT INTO `Product` VALUES ('P01','Two-Day Park A Admission'),('P02','Two-Day Multi-Park Admission'),('P03','Standard Park A Express'),('P04','Standard Park B Express');
/*!40000 ALTER TABLE `Product` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `TicketType`
--

DROP TABLE IF EXISTS `TicketType`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `TicketType` (
  `ProductID` varchar(10) NOT NULL,
  `MaxVisitDays` int NOT NULL,
  PRIMARY KEY (`ProductID`),
  CONSTRAINT `fk_tickettype_product` FOREIGN KEY (`ProductID`) REFERENCES `Product` (`ProductID`),
  CONSTRAINT `chk_tickettype_days` CHECK ((`MaxVisitDays` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `TicketType`
--

LOCK TABLES `TicketType` WRITE;
/*!40000 ALTER TABLE `TicketType` DISABLE KEYS */;
INSERT INTO `TicketType` VALUES ('P01',2),('P02',2);
/*!40000 ALTER TABLE `TicketType` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `TicketTypePark`
--

DROP TABLE IF EXISTS `TicketTypePark`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `TicketTypePark` (
  `ProductID` varchar(10) NOT NULL,
  `ParkID` varchar(10) NOT NULL,
  PRIMARY KEY (`ProductID`,`ParkID`),
  KEY `fk_ticketpark_park` (`ParkID`),
  CONSTRAINT `fk_ticketpark_park` FOREIGN KEY (`ParkID`) REFERENCES `Park` (`ParkID`),
  CONSTRAINT `fk_ticketpark_type` FOREIGN KEY (`ProductID`) REFERENCES `TicketType` (`ProductID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `TicketTypePark`
--

LOCK TABLES `TicketTypePark` WRITE;
/*!40000 ALTER TABLE `TicketTypePark` DISABLE KEYS */;
INSERT INTO `TicketTypePark` VALUES ('P01','PA'),('P02','PA'),('P02','PB');
/*!40000 ALTER TABLE `TicketTypePark` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-01 17:30:14
