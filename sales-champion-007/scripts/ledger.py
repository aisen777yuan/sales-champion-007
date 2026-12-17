#!/usr/bin/env python3
"""Local customer analysis/feedback ledger. No network or authentication service."""
import argparse
import datetime as dt
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

STATUSES = dict(zip('ABCDEFGHI', ['已成交','谈判中','已报价','已测试','持续跟进','待客户回复','暂无需求','已流失','尚未执行']))

def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))

def required(obj, keys):
    for key in keys:
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError('必填非空文字字段：' + key)

def date(value):
    return dt.date.fromisoformat(value)

def local_today(config):
    try:
        return dt.datetime.now(ZoneInfo(config['timezone'])).date()
    except ZoneInfoNotFoundError:
        if config['timezone'] == 'Asia/Shanghai':
            return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
        raise ValueError('此环境缺少时区资料，请安装 tzdata 或使用 Asia/Shanghai')

def workday(day, config):
    key = day.isoformat()
    if key in config.get('extra_workdays', []):
        return True
    return day.weekday() in config['weekdays'] and key not in config.get('holidays', [])

def next_workday(day, config):
    for offset in range(1, 370):
        candidate = day + dt.timedelta(days=offset)
        if workday(candidate, config):
            return candidate.isoformat()
    raise ValueError('日历没有可用的下一个工作日')

@contextmanager
def connect(directory):
    db = sqlite3.connect(directory / 'ledger.sqlite3', timeout=15)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()

def pending(db, today):
    return [dict(r) for r in db.execute('SELECT client_id,client_name,day,due_date FROM tasks WHERE feedback IS NULL AND due_date<=? ORDER BY day,client_id', (today.isoformat(),))]

def event(db, kind, client_id, day, data):
    db.execute('INSERT INTO events(kind,client_id,day,created_at,payload) VALUES(?,?,?,?,?)',
               (kind,client_id,day,dt.datetime.now(dt.timezone.utc).isoformat(),json.dumps(data,ensure_ascii=False)))

def initialize(directory, args):
    directory.mkdir(parents=True, exist_ok=True)
    if (directory/'config.json').exists() or (directory/'ledger.sqlite3').exists():
        raise ValueError('已有台账，拒绝覆盖；请使用现有配置')
    required(vars(args), ['employee','team'])
    config = dict(employee=args.employee, team=args.team, timezone='Asia/Shanghai',
                  weekdays=[0,1,2,3,4], holidays=[], extra_workdays=[], calendar_confirmed=False)
    with connect(directory) as db:
        db.executescript('''
        CREATE TABLE tasks(client_id TEXT NOT NULL, client_name TEXT NOT NULL,
        day TEXT NOT NULL, due_date TEXT NOT NULL, analysis TEXT NOT NULL,
        feedback TEXT, updated_at TEXT NOT NULL, PRIMARY KEY(client_id,day));
        CREATE TABLE events(id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
        client_id TEXT NOT NULL, day TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL);
        ''')
        db.commit()
    (directory/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    emit(dict(initialized=True, config=config, data_dir=str(directory), notice='本机自报身份，无账号认证/团队权限；默认周一至五，请核对公司日历'))

def load_config(directory):
    config=json.loads((directory/'config.json').read_text(encoding='utf-8'))
    required(config, ['employee','team','timezone'])
    weekdays=config.get('weekdays')
    if not isinstance(weekdays,list) or not weekdays or any(type(x) is not int or x not in range(7) for x in weekdays):
        raise ValueError('weekdays 必须是非空的 0–6 整数列表')
    for key in ['holidays','extra_workdays']:
        if not isinstance(config.get(key),list):
            raise ValueError(key+' 必须是日期列表')
        for item in config[key]: date(item)
    if not (directory/'ledger.sqlite3').is_file():
        raise ValueError('原台账数据库缺失，不得当作空台账放行')
    return config

def run(args):
    directory=Path(args.data_dir).expanduser().resolve()
    if args.command=='init':
        return initialize(directory,args)
    config=load_config(directory)
    today=local_today(config)
    with connect(directory) as db:
        if args.command=='gate':
            rows=pending(db,today)
            emit(dict(blocked=bool(rows),pending=rows,employee=config['employee'],team=config['team'],today=str(today),calendar_confirmed=config.get('calendar_confirmed',False)))
        elif args.command=='analyze':
            payload=json.loads(Path(args.input).read_text(encoding='utf-8'))
            required(payload,['client_id','client_name','basis','summary','strategy','script','next_action','next_time'])
            with db:
                db.execute('BEGIN IMMEDIATE')
                rows=pending(db,today)
                if rows:
                    emit(dict(blocked=True,pending=rows,saved=False))
                    return 2
                day=today.isoformat()
                due=next_workday(today,config)
                db.execute('''INSERT INTO tasks VALUES(?,?,?,?,?,NULL,?)
                ON CONFLICT(client_id,day) DO UPDATE SET client_name=excluded.client_name,
                due_date=excluded.due_date,analysis=excluded.analysis,feedback=NULL,updated_at=excluded.updated_at''',
                (payload['client_id'],payload['client_name'],day,due,json.dumps(payload,ensure_ascii=False),dt.datetime.now(dt.timezone.utc).isoformat()))
                event(db,'analysis',payload['client_id'],day,payload)
            emit(dict(saved=True,client_id=payload['client_id'],day=day,due_date=due,feedback_complete=False))
        elif args.command=='feedback':
            day=date(args.day).isoformat()
            payload=json.loads(Path(args.input).read_text(encoding='utf-8'))
            required(payload,['actual_action','customer_reply','status','next_action','next_time'])
            if payload['status'] not in STATUSES: raise ValueError('status 必须为 A–I')
            if payload['status'] in ['A','H']: required(payload,['result_basis'])
            with db:
                db.execute('BEGIN IMMEDIATE')
                row=db.execute('SELECT 1 FROM tasks WHERE client_id=? AND day=?',(args.client_id,day)).fetchone()
                if row is None: raise ValueError('未找到该客户当天分析，请核对编号/日期，不创建虚假历史记录')
                db.execute('UPDATE tasks SET feedback=?,updated_at=? WHERE client_id=? AND day=?',
                           (json.dumps(payload,ensure_ascii=False),dt.datetime.now(dt.timezone.utc).isoformat(),args.client_id,day))
                event(db,'feedback',args.client_id,day,payload)
            emit(dict(saved=True,feedback_complete=True,status=STATUSES[payload['status']],pending=pending(db,today)))
        elif args.command=='report':
            day=date(args.day).isoformat() if args.day else today.isoformat()
            rows=[]
            for record in db.execute('SELECT * FROM tasks WHERE day=? ORDER BY client_id',(day,)):
                row=dict(record)
                row['analysis']=json.loads(row['analysis'])
                row['feedback']=json.loads(row['feedback']) if row['feedback'] else None
                rows.append(row)
            completed=sum(r['feedback'] is not None for r in rows)
            counts={code:sum(r['feedback'] is not None and r['feedback']['status']==code for r in rows) for code in STATUSES}
            emit(dict(day=day,employee=config['employee'],team=config['team'],analyzed=len(rows),feedback_complete=completed,
                      feedback_missing=len(rows)-completed,feedback_rate=completed/len(rows) if rows else None,
                      statuses=counts,rows=rows,overdue=pending(db,today),scope='本台账所选日期分析客户，截至查询时反馈，不是公司订单统计'))
        elif args.command=='history':
            emit(dict(client_id=args.client_id,events=[dict(r) | {'payload':json.loads(r['payload'])} for r in db.execute('SELECT * FROM events WHERE client_id=? ORDER BY id',(args.client_id,))]))
    return 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',required=True,help='固定台账目录，跨聊天复用')
    commands=parser.add_subparsers(dest='command',required=True)
    init=commands.add_parser('init');init.add_argument('--employee',required=True);init.add_argument('--team',required=True)
    commands.add_parser('gate')
    analysis=commands.add_parser('analyze');analysis.add_argument('--input',required=True,help='UTF-8 JSON 文件')
    feedback=commands.add_parser('feedback');feedback.add_argument('--client-id',required=True);feedback.add_argument('--day',required=True);feedback.add_argument('--input',required=True)
    report=commands.add_parser('report');report.add_argument('--day')
    history=commands.add_parser('history');history.add_argument('--client-id',required=True)
    args=parser.parse_args()
    try:
        return run(args) or 0
    except (ValueError,KeyError,OSError,sqlite3.Error) as exc:
        emit(dict(error=str(exc),saved=False));return 1

if __name__=='__main__':
    raise SystemExit(main())
