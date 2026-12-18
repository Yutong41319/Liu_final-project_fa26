"""A separate synthetic validation day: sparse samples, no feedback, one open event."""
from datetime import datetime,date,timedelta
from uuid import uuid5,NAMESPACE_URL
import pymysql


def main():
    connection=pymysql.connect(host='127.0.0.1',user='root',database='orlando_p4',charset='utf8mb4',autocommit=False)
    day=date(2026,11,21)
    with connection:
        with connection.cursor() as cursor:
            for index in range(1,5):
                suffix=f'{900000+index:06d}'
                guest,order,line,ticket='VG'+suffix,'VO'+suffix,'VL'+suffix,'VT'+suffix
                purchased=datetime(2026,11,20,18)
                cursor.execute('INSERT INTO Guest (GuestID,Fname,Lname,Email) VALUES (%s,%s,%s,NULL) ON DUPLICATE KEY UPDATE Fname=VALUES(Fname)',(guest,'Demo',f'Validation{index}'))
                cursor.execute('INSERT INTO Orders VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE BuyerGuestID=VALUES(BuyerGuestID)',(order,guest,purchased))
                cursor.execute('INSERT INTO OrderLine VALUES (%s,%s,%s,1,200) ON DUPLICATE KEY UPDATE ProductID=VALUES(ProductID)',(line,order,'P02'))
                cursor.execute('INSERT INTO Payment VALUES (%s,%s,200,%s,%s) ON DUPLICATE KEY UPDATE Amount=VALUES(Amount)',('VM'+suffix,order,'SIMULATED',purchased+timedelta(minutes=1)))
                cursor.execute('INSERT INTO AdmissionTicket VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE ValidThrough=VALUES(ValidThrough)',(ticket,line,guest,day,day))
                cursor.execute('INSERT INTO ParkEntry VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE EnteredAt=VALUES(EnteredAt)',('VE'+suffix,ticket,'PB',datetime(2026,11,21,9)))
                joined=datetime(2026,11,21,9,index*5)
                boarded=joined+timedelta(minutes=7 if index==1 else 12) if index<=2 else None
                left=joined+timedelta(minutes=8) if index==3 else None
                qid=str(uuid5(NAMESPACE_URL,f'orlando-validation-v1/{index}'))
                cursor.execute('''INSERT INTO QueueVisit VALUES (%s,%s,'A06','REGULAR',NULL,%s,%s,%s,'VALIDATION_ONLY')
                    ON DUPLICATE KEY UPDATE JoinedAt=VALUES(JoinedAt),BoardedAt=VALUES(BoardedAt),LeftAt=VALUES(LeftAt)''',(qid,ticket,joined,boarded,left))
        connection.commit()
    print('Validation fixture ready: A06, 2026-11-21, 4 visits / 2 boarded / 1 left / 1 open, no new feedback.')


if __name__=='__main__':
    main()
