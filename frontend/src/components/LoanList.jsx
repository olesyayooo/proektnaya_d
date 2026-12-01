import { useState } from 'react';
import { query } from '../lib/api';
import { date, pageSize, statuses } from '../lib/format';
import { useData } from '../hooks/useData';
import { Feedback, Pagination } from './Feedback';

export function LoanList({ token, endpoint, revision, librarian }) {
  const [status, setStatus] = useState(() => {const value=new URLSearchParams(window.location.search).get('status');return value in statuses ? value : '';});
  const [overdue, setOverdue] = useState(() => new URLSearchParams(window.location.search).get('overdue') === 'true');
  const [skip, setSkip] = useState(0);
  const state = useData(`${endpoint}?${query({ status, overdue: overdue || '', skip, limit: pageSize })}`, token, revision);
  return <>
    <div className="filters">
      <label>Статус<select value={status} onChange={event => { setStatus(event.target.value); setSkip(0); }}>
        <option value="">Все выдачи</option>
        {Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label className="check"><input type="checkbox" checked={overdue} onChange={event => { setOverdue(event.target.checked); setSkip(0); }}/> Только с просрочкой</label>
    </div>
    <Feedback state={state} empty="Выдач по выбранным условиям пока нет."/>
    <ul className="rows loans">{state.result?.data.map(loan => <li key={loan.id}><div>
      <strong>{loan.book.title}</strong>
      <div className="muted">{loan.book.author}{librarian ? ` · ${loan.reader.name} · № ${loan.copy_id}` : ''}</div>
    </div><div>Вернуть до {date(loan.due_date)}</div>
    <span className={`badge ${loan.overdue ? 'late' : 'available'}`}>{statuses[loan.status]}{loan.overdue ? ` · просрочка: ${loan.overdue_days} дн.` : ''}</span></li>)}</ul>
    {state.result && <Pagination skip={skip} total={state.result.total} setSkip={setSkip}/>}
  </>;
}
