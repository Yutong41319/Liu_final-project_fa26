"""Deterministic full-day synthetic dataset refresh, schema unchanged.
Opening: 09:00. Last queue admission: before 20:00. Last outcome: 21:00.
Preserves original ticket identities, manual events and historical evidence.
Run without --apply to validate only; --apply commits; --check-existing verifies idempotence.
"""
import argparse
import hashlib
import json
import os
import random
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

import pymysql

SOURCE = 'SIMULATED_FULLDAY_V2'
HOURS = list(range(9,20))
COUNTS = [4,5,7,9,10,12,12,10,8,6,5]
FACTORS = [.55,.72,.90,1.10,1.35,1.50,1.42,1.20,1.00,.78,.62]
SETTINGS = [('A01','PA','P03',45),('A02','PA','P03',35),('A03','PA',None,55),
            ('A04','PB','P04',50),('A05','PB','P04',30),('A06','PB',None,40)]
BY_ID = {row[0]:row for row in SETTINGS}
FIELDS = {
 'Guest':'GuestID,Fname,Lname,Email',
 'Orders':'OrderID,BuyerGuestID,OrderAt',
 'OrderLine':'OrderLineID,OrderID,ProductID,Quantity,UnitPrice',
 'Payment':'PaymentID,OrderID,Amount,PaymentMethod,PaidAt',
 'AdmissionTicket':'TicketID,OrderLineID,HolderGuestID,ValidFrom,ValidThrough',
 'ParkEntry':'ParkEntryID,TicketID,ParkID,EnteredAt',
 'ExpressPass':'ExpressPassID,OrderLineID,HolderGuestID,ValidDate',
 'ExpressRedemption':'RedemptionID,ExpressPassID,AttractionID,RedeemedAt',
 'QueueVisit':'QueueVisitID,TicketID,AttractionID,QueueType,ExpressPassID,JoinedAt,BoardedAt,LeftAt,DataSource'
}


def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,default=str).encode()).hexdigest()


def connect():
    return pymysql.connect(host=os.getenv('DB_HOST','127.0.0.1'),port=int(os.getenv('DB_PORT','3306')),
        user=os.getenv('DB_USER','root'),password=os.getenv('DB_PASSWORD',''),database='orlando_p4',
        charset='utf8mb4',autocommit=False,cursorclass=pymysql.cursors.DictCursor)


def fetch(cursor,table):
    cursor.execute(f'SELECT * FROM `{table}`')
    return cursor.fetchall()


def make_outcome(rng,day,aid,queue_type,joined):
    mean=BY_ID[aid][3]*FACTORS[joined.hour-9]
    mean*=1.12 if day.weekday()>=5 else (1.06 if day.weekday()==4 else .98)
    if aid=='A04' and day==date(2026,11,18) and 13<=joined.hour<=15:
        mean*=1.35
    if queue_type=='EXPRESS':
        mean*=.82 if aid=='A02' and day==date(2026,11,17) and 13<=joined.hour<=14 else .45
    seconds=max(120,min(int(rng.gauss(mean,mean*.22)*60),7200))
    close=datetime.combine(day,datetime.min.time()).replace(hour=21)
    seconds=min(seconds,int((close-joined).total_seconds()))
    leaving=rng.random()<min(.18,(.015+seconds/60000) if queue_type=='REGULAR' else (.01+seconds/120000))
    duration=int(seconds*rng.uniform(.3,.85)) if leaving else seconds
    ended=joined+timedelta(seconds=duration)
    return (None,ended) if leaving else (ended,None)


def build_plan(cursor):
    existing_queues=fetch(cursor,'QueueVisit')
    existing_by_id={row['QueueVisitID']:row for row in existing_queues}
    tickets={row['TicketID']:row for row in fetch(cursor,'AdmissionTicket')}
    lines={row['OrderLineID']:row for row in fetch(cursor,'OrderLine')}
    coverage={(row['ProductID'],row['AttractionID']) for row in fetch(cursor,'ExpressPassTypeAttraction')}
    ticket_coverage={(row['ProductID'],row['ParkID']) for row in fetch(cursor,'TicketTypePark')}
    for aid,park,product,_ in SETTINGS:
        assert ('P02',park) in ticket_coverage
        if product:
            assert (product,aid) in coverage
    # Reuse the original 1,400 visitors and all their identity references.
    old_number,new_number,group_number=0,0,0
    rows={table:[] for table in FIELDS}
    primary=[]
    old_updates=[]
    redemption_updates=[]
    identities={}
    groups=defaultdict(list)
    for day_index in range(7):
        day=date(2026,11,14)+timedelta(days=day_index)
        midnight=datetime.combine(day,datetime.min.time())
        for aid,park,express_product,_ in SETTINGS:
            for queue_type in (['REGULAR','EXPRESS'] if express_product else ['REGULAR']):
                group_number+=1
                rng=random.Random(2601217+group_number)
                allocation=[hour for hour,count in zip(HOURS,COUNTS) for _ in range(count)]
                rng.shuffle(allocation)
                for index,hour in enumerate(allocation):
                    joined=midnight.replace(hour=hour,minute=rng.randrange(1 if hour==9 else 0,60),second=rng.randrange(60))
                    boarded,left=make_outcome(rng,day,aid,queue_type,joined)
                    is_express=queue_type=='EXPRESS'
                    if index<20:
                        old_number+=1
                        suffix=f'{old_number:06d}'
                        ticket_id='DT'+suffix
                        queue_id=str(uuid5(NAMESPACE_URL,'orlando-p4-demo-v1/'+suffix))
                        current=existing_by_id.get(queue_id)
                        assert current is not None,'An original batch event is missing.'
                        assert current['TicketID']==ticket_id and current['AttractionID']==aid and current['QueueType']==queue_type
                        ticket=tickets[ticket_id]
                        guest_id=ticket['HolderGuestID']
                        order_id=lines[ticket['OrderLineID']]['OrderID']
                        assert ticket['ValidFrom']<=day<=ticket['ValidThrough']
                        pass_id=current['ExpressPassID']
                        old_updates.append((joined,boarded,left,SOURCE,queue_id))
                        if is_express:
                            redemption_updates.append((joined,pass_id,aid))
                    else:
                        new_number+=1
                        suffix=f'{new_number:06d}'
                        guest_id,order_id,ticket_id='FG'+suffix,'FO'+suffix,'FT'+suffix
                        admission_line,express_line='FA'+suffix,'FX'+suffix
                        pass_id='FP'+suffix if is_express else None
                        queue_id=str(uuid5(NAMESPACE_URL,'orlando-full-day-v2/primary/'+suffix))
                        purchased=(midnight-timedelta(days=1)).replace(hour=18)
                        rows['Guest'].append((guest_id,'Demo',f'FullDay{suffix}',None))
                        rows['Orders'].append((order_id,guest_id,purchased))
                        rows['OrderLine'].append((admission_line,order_id,'P02',1,200))
                        rows['Payment'].append(('FM'+suffix,order_id,300 if is_express else 200,'SIMULATED',purchased+timedelta(minutes=1)))
                        rows['AdmissionTicket'].append((ticket_id,admission_line,guest_id,day,day))
                        rows['ParkEntry'].append(('FE'+suffix,ticket_id,park,midnight.replace(hour=9)))
                        if is_express:
                            rows['OrderLine'].append((express_line,order_id,express_product,1,100))
                            rows['ExpressPass'].append((pass_id,express_line,guest_id,day))
                            rows['ExpressRedemption'].append(('FR'+suffix,pass_id,aid,joined))
                    event=(queue_id,ticket_id,aid,queue_type,pass_id,joined,boarded,left,SOURCE)
                    if index>=20:
                        rows['QueueVisit'].append(event)
                    primary.append(event)
                    identities[ticket_id]={'GuestID':guest_id,'OrderID':order_id,'VisitDate':day,'PrimaryAttraction':aid}
                    groups[(day,aid)].append(ticket_id)
    assert old_number==1400
    expected=list(primary)
    # Some visitors make a second, non-overlapping visit in the same park.
    for event in primary:
        queue_id,ticket_id,aid,_,_,joined,boarded,left,_=event
        rng=random.Random(int(hashlib.sha256(ticket_id.encode()).hexdigest()[:12],16))
        ended=boarded or left
        if rng.random()>=.35 or ended.hour>=18:
            continue
        others=[a for a,p,_,_ in SETTINGS if p==BY_ID[aid][1] and a!=aid]
        second_aid=rng.choice(others)
        second_join=ended+timedelta(minutes=rng.randint(30,50))
        if second_join.hour>=20:
            continue
        second_boarded,second_left=make_outcome(rng,second_join.date(),second_aid,'REGULAR',second_join)
        second_id=str(uuid5(NAMESPACE_URL,'orlando-full-day-v2/secondary/'+ticket_id))
        secondary=(second_id,ticket_id,second_aid,'REGULAR',None,second_join,second_boarded,second_left,SOURCE)
        rows['QueueVisit'].append(secondary)
        expected.append(secondary)

    planned_ids={event[0] for event in expected}
    old_batch_ids={update[-1] for update in old_updates}
    assert len(planned_ids)==len(expected)
    unexpected=[row for row in existing_queues if row['DataSource']==SOURCE and row['QueueVisitID'] not in planned_ids]
    assert not unexpected,'Unexpected full-day rows found; refusing to remove them.'
    # Preserve unrelated events and reject overlaps rather than alter manual data.
    per_guest=defaultdict(list)
    for event in expected:
        _,ticket,_,_,_,joined,boarded,left,_=event
        assert 9<=joined.hour<20 and (boarded or left)<=joined.replace(hour=21,minute=0,second=0)
        assert (boarded is None)!=(left is None) and (boarded or left)>joined
        per_guest[identities[ticket]['GuestID']].append((joined,boarded or left))
    for row in existing_queues:
        if row['QueueVisitID'] in planned_ids:
            continue
        holder=tickets[row['TicketID']]['HolderGuestID']
        per_guest[holder].append((row['JoinedAt'],row['BoardedAt'] or row['LeftAt'] or datetime.max))
    for intervals in per_guest.values():
        intervals.sort()
        assert all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])), 'Overlapping holder visits detected.'

    # Whole-visit comments have complete identity but no attraction/event link.
    whole=[]
    themes=[
      'Overall, the park was enjoyable, but waiting across the day made it difficult to fit everything in. More reliable wait information would help.',
      'We enjoyed several attractions during our visit. Clearer park maps and entrance directions would make the day easier.',
      'The staff were friendly throughout our visit, although busy periods felt crowded and queues sometimes seemed slow.',
      'Express access helped us plan the day, but its value felt less clear when some queues were still busy.',
      'Our overall visit was smooth and enjoyable. Helpful staff and clear directions made moving around the park easier.',
      'We had a mixed experience today. Some queues moved quickly, while other parts of the visit involved longer waits and confusing signs.'
    ]
    ticket_events=defaultdict(list)
    for event in expected:
        ticket_events[event[1]].append(event)
    for day_index in range(7):
        day=date(2026,11,14)+timedelta(days=day_index)
        for position,(aid,_,_,_) in enumerate(SETTINGS):
            candidates=groups[(day,aid)]
            if position==3:
                candidates=[ticket for ticket in candidates if any(event[3]=='EXPRESS' for event in ticket_events[ticket])]
                assert candidates, 'Express-value example requires an Express holder.'
            chosen=sorted(candidates,key=lambda ticket:(-len(ticket_events[ticket]),ticket))[position%min(6,len(candidates))]
            identity=identities[chosen]
            document_id=str(uuid5(NAMESPACE_URL,f'orlando-full-day-v2/whole/{day}/{position}'))
            submitted=datetime.combine(day,datetime.min.time()).replace(hour=21,minute=10+position*7)
            if position%3==0:
                submitted=(submitted+timedelta(days=1)).replace(hour=10)
            whole.append({'DocumentID':document_id,'GuestID':identity['GuestID'],'TicketID':chosen,
                'OrderID':identity['OrderID'],'VisitDate':day,'Body':themes[position],
                'SubmittedAt':submitted})
    return rows,old_updates,redemption_updates,expected,whole,existing_queues,identities


def protected_hashes(cursor):
    result={}
    for table in ['ImprovementTask','ImprovementTaskEvent','OperationalTaskEvidence','ReviewIssue','TaskReviewLink']:
        result[table]=digest(sorted(fetch(cursor,table),key=lambda row:str(sorted(row.items()))))
    cursor.execute('SELECT VersionID,Kind,SourceHash,SnapshotJSON,ResultsJSON,MetricsJSON,SHA2(ModelBlob,256) AS BlobHash FROM FeedbackModelVersion ORDER BY VersionID')
    result['ModelVersions']=cursor.fetchall()
    return result


def verify(cursor,expected,whole,identities):
    cursor.execute('SELECT * FROM QueueVisit WHERE DataSource=%s',(SOURCE,))
    actual={row['QueueVisitID']:row for row in cursor.fetchall()}
    assert len(actual)==len(expected)
    columns=FIELDS['QueueVisit'].split(',')
    for event in expected:
        assert tuple(actual[event[0]][key] for key in columns)==event
    for row in whole:
        cursor.execute('SELECT d.Body,d.QueueVisitID,c.* FROM FeedbackDocument d JOIN FeedbackContext c USING(DocumentID) WHERE d.DocumentID=%s',(row['DocumentID'],))
        saved=cursor.fetchone()
        assert saved and saved['Body']==row['Body'] and saved['Scope']=='WHOLE_VISIT'
        assert saved['AttractionID'] is None and saved['QueueVisitID'] is None
        assert all(saved[key]==row[key] for key in ['GuestID','TicketID','OrderID','VisitDate'])
    cursor.execute('''SELECT COUNT(*) AS InvalidRows FROM QueueVisit q JOIN AdmissionTicket t USING(TicketID)
      JOIN Attraction a USING(AttractionID) WHERE q.DataSource=%s AND
      (DATE(q.JoinedAt)<t.ValidFrom OR DATE(q.JoinedAt)>t.ValidThrough OR
       COALESCE(q.BoardedAt,q.LeftAt)<=q.JoinedAt OR
       NOT EXISTS(SELECT 1 FROM ParkEntry p WHERE p.TicketID=q.TicketID AND p.ParkID=a.ParkID
         AND DATE(p.EnteredAt)=DATE(q.JoinedAt) AND p.EnteredAt<=q.JoinedAt))''',(SOURCE,))
    assert cursor.fetchone()['InvalidRows']==0
    cursor.execute('''SELECT COUNT(*) AS InvalidRows FROM QueueVisit q
      JOIN ExpressPass ep ON ep.ExpressPassID=q.ExpressPassID
      JOIN AdmissionTicket t ON t.TicketID=q.TicketID
      JOIN OrderLine ol ON ol.OrderLineID=ep.OrderLineID
      WHERE q.DataSource=%s AND q.QueueType='EXPRESS' AND
       (ep.HolderGuestID<>t.HolderGuestID OR ep.ValidDate<>DATE(q.JoinedAt) OR
        NOT EXISTS(SELECT 1 FROM ExpressPassTypeAttraction c WHERE c.ProductID=ol.ProductID AND c.AttractionID=q.AttractionID) OR
        NOT EXISTS(SELECT 1 FROM ExpressRedemption r WHERE r.ExpressPassID=q.ExpressPassID AND r.AttractionID=q.AttractionID AND r.RedeemedAt=q.JoinedAt))''',(SOURCE,))
    assert cursor.fetchone()['InvalidRows']==0


def run(apply=False,check=False):
    connection=connect()
    locks=[]
    try:
        with connection.cursor() as cursor:
            for name in ['orlando_full_day_v2_refresh','orlando_p4_feedback_worker']:
                cursor.execute('SELECT GET_LOCK(%s,30) AS Acquired',(name,))
                assert cursor.fetchone()['Acquired']==1,'A conflicting process is busy.'
                locks.append(name)
            protected=protected_hashes(cursor)
            plan=build_plan(cursor)
            rows,updates,redemptions,events,whole,existing,identities=plan
            manual_before=[row for row in existing if row['DataSource'] not in ['SIMULATED_BATCH',SOURCE]]
            summary={'primary_visits':7*10*sum(COUNTS),
              'planned_visits':len(events),'existing_batch_events_updated':len(updates),
              'new_visitors':len(rows['Guest']),'whole_visit_comments':len(whole),
              'date_range':['2026-11-14','2026-11-20'],'queue_entry_hours':'09:00 through 19:59:59',
              'latest_outcome':'21:00','source':SOURCE,
              'synthetic':True,'disclaimer':'Distributions and congestion examples are generator assumptions, not real park measurements.'}
            summary['primary_visits']=7*10*sum(COUNTS)
            if check:
                verify(cursor,events,whole,identities)
                print('PASS existing full-day dataset equals deterministic plan; no inserts or updates performed.')
                print(json.dumps(summary,indent=2))
                return summary
            if not apply:
                print('Validated plan only; database unchanged.')
                print(json.dumps(summary,indent=2))
                return summary
            for table,data in rows.items():
                if table=='QueueVisit':
                    continue
                if not data:
                    continue
                fields=FIELDS[table].split(',')
                placeholders=','.join(['%s']*len(fields))
                updates_sql=','.join(f'`{field}`=VALUES(`{field}`)' for field in fields[1:])
                cursor.executemany(f'INSERT INTO `{table}` ({FIELDS[table]}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates_sql}',data)
            cursor.executemany('UPDATE QueueVisit SET JoinedAt=%s,BoardedAt=%s,LeftAt=%s,DataSource=%s WHERE QueueVisitID=%s',updates)
            cursor.executemany('UPDATE ExpressRedemption SET RedeemedAt=%s WHERE ExpressPassID=%s AND AttractionID=%s',redemptions)
            data=rows['QueueVisit']
            fields=FIELDS['QueueVisit'].split(',')
            sql=f"INSERT INTO QueueVisit ({FIELDS['QueueVisit']}) VALUES ({','.join(['%s']*len(fields))}) ON DUPLICATE KEY UPDATE "+','.join(f'`{field}`=VALUES(`{field}`)' for field in fields[1:])
            cursor.executemany(sql,data)
            added_feedback=0
            for row in whole:
                cursor.execute('SELECT DocumentID,Body FROM FeedbackDocument WHERE DocumentID=%s',(row['DocumentID'],))
                previous=cursor.fetchone()
                if previous:
                    assert previous['Body']==row['Body'],'Existing whole-visit comment differs.'
                    continue
                cursor.execute('''INSERT INTO FeedbackDocument
                   (DocumentID,OriginalFeedbackID,QueueVisitID,Body,Source,CreatedAt,UpdatedAt)
                   VALUES (%s,NULL,NULL,%s,%s,%s,%s)''',
                   (row['DocumentID'],row['Body'],'Part IV constructed whole-visit feedback',row['SubmittedAt'],row['SubmittedAt']))
                cursor.execute('''INSERT INTO FeedbackContext
                   (DocumentID,GuestID,TicketID,OrderID,AttractionID,VisitDate,Scope,ContextSource)
                   VALUES (%s,%s,%s,%s,NULL,%s,'WHOLE_VISIT',%s)''',
                   (row['DocumentID'],row['GuestID'],row['TicketID'],row['OrderID'],row['VisitDate'],'Constructed identified visit context'))
                added_feedback+=1
            verify(cursor,events,whole,identities)
            after=protected_hashes(cursor)
            assert protected==after,'Historical evidence changed; rolling back.'
            cursor.execute('SELECT * FROM QueueVisit WHERE DataSource NOT IN (%s,%s)',('SIMULATED_BATCH',SOURCE))
            assert digest(sorted(manual_before,key=lambda r:r['QueueVisitID']))==digest(sorted(cursor.fetchall(),key=lambda r:r['QueueVisitID']))
            connection.commit()
            summary['new_whole_visit_feedback_added']=added_feedback
            print('Committed full-day refresh; historical evidence and manual events preserved.')
            print(json.dumps(summary,indent=2))
            Path(__file__).with_name('refresh_summary.json').write_text(json.dumps(summary,indent=2))
            return summary
    finally:
        connection.rollback()
        with connection.cursor() as cursor:
            for name in reversed(locks):
                cursor.execute('SELECT RELEASE_LOCK(%s)',(name,))
        connection.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--check-existing',action='store_true')
    args=parser.parse_args()
    run(args.apply,args.check_existing)
