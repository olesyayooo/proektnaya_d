import { RouteLink } from '../components/RouteLink';
import { useState } from 'react';
import { staffLinks } from '../app/routes';
import { ActionForm } from '../components/ActionForm';
import { LoanList } from '../components/LoanList';
import { Feedback } from '../components/Feedback';
import { useData } from '../hooks/useData';
import { query, request } from '../lib/api';
import { date, reasons } from '../lib/format';

const staffCopy = {
  '/staff/issue': 'Оформите выдачу по инвентарному номеру и читательскому билету.',
  '/staff/return': 'Примите книгу и закройте её выдачу.',
  '/staff/readers': 'Найдите читателя и просмотрите историю выдач.',
  '/staff/inventory': 'Найдите книгу по инвентарному номеру экземпляра.',
  '/staff/write-off': 'Проверьте экземпляр и укажите причину списания.',
  '/staff/journal': 'Выдачи, возвраты и просрочки библиотеки.',
};
const requestedCopy = new URLSearchParams(window.location.search).get('copy') || '';
const initialCopy = /^[1-9][0-9]*$/.test(requestedCopy) ? requestedCopy : '';
const copyField = <label>Инвентарный номер<input name="copy" type="number" min="1" defaultValue={initialCopy} placeholder="Например, 100001" required/></label>;
const cardField = <label>Номер читательского билета<input name="card" inputMode="numeric" pattern="[0-9]+" placeholder="Номер с читательского билета" required/></label>;

function Circulation({ token, changed, issuing, embedded = false }) {
  const form = <ActionForm label={issuing ? 'Выдать книгу' : 'Принять возврат'} onSubmit={async form => {
    const body = { copy_id: Number(form.get('copy')) };
    if (issuing) {body.reader_card = form.get('card');body.due_date = form.get('due');}
    const { data } = await request(issuing ? '/loans' : '/loans/return', { token, body });
    changed();
    return issuing ? `«${data.book.title}» выдана до ${date(data.due_date)}.` : `«${data.book.title}» возвращена в фонд.`;
  }}>
    {copyField}{issuing && <>{cardField}<label>Вернуть до<input name="due" type="date" required/></label></>}
  </ActionForm>;
  return embedded ? form : <section className="panel desk-form-panel">{form}</section>;
}

function Readers({ token, revision, embedded = false }) {
  const [reader, setReader] = useState(null);
  return <>
    <div className={embedded ? '' : 'panel desk-form-panel'}><ActionForm label="Найти читателя" onSubmit={async form => {
      setReader(null);const result = await request(`/readers?${query({ reader_card: form.get('card') })}`, { token });setReader(result.data);
    }}>{cardField}</ActionForm></div>
    {reader && <section className="panel result-panel"><h2>{reader.name}</h2><p>Билет № {reader.reader_card}</p><LoanList key={reader.id} endpoint={`/readers/${reader.id}/loans`} token={token} revision={revision}/></section>}
  </>;
}

function CopySummary({ copy }) {
  return <div className="copy-summary"><div><p className="desk-eyebrow">Инвентарный № {copy.id}</p><h2><RouteLink to={`/catalog/${copy.book.id}`}>{copy.book.title}</RouteLink></h2><p className="muted">{copy.book.author} · {copy.book.publisher}, {copy.book.publication_year}</p></div><span className={`badge ${copy.is_written_off ? 'unavailable' : copy.active_loan ? '' : 'available'}`}>{copy.is_written_off ? 'Списан' : copy.active_loan ? 'На руках' : 'В наличии'}</span>{copy.active_loan && <p>Вернуть до {date(copy.active_loan.due_date)}</p>}{copy.is_written_off && <p>Причина: {reasons[copy.write_off_reason] || 'Не указана'}</p>}</div>;
}

function Inventory({ token, embedded = false }) {
  const [copy, setCopy] = useState(null);
  return <>
    <div className={embedded ? '' : 'panel desk-form-panel'}><ActionForm label="Найти экземпляр" onSubmit={async form => {
      setCopy(null);const result = await request(`/books/copies/${form.get('copy')}`, { token });setCopy(result.data);
    }}>{copyField}</ActionForm></div>
    {copy && <section className="panel result-panel"><CopySummary copy={copy}/>{!copy.is_written_off && <div className="book-actions"><RouteLink className="button" to={copy.active_loan ? `/staff/return?copy=${copy.id}` : `/staff/issue?copy=${copy.id}`}>{copy.active_loan ? 'Оформить возврат' : 'Выдать книгу'}</RouteLink><RouteLink className="button secondary" to={`/staff/write-off?copy=${copy.id}`}>Перейти к списанию</RouteLink></div>}</section>}
  </>;
}

function WriteOff({ token, changed }) {
  const [copy, setCopy] = useState(null);
  return <div className="write-off-workspace"><section className="panel desk-form-panel"><h2>Проверить экземпляр</h2><p className="muted">Перед списанием найдите физическую книгу по её инвентарному номеру.</p><ActionForm label="Проверить экземпляр" onSubmit={async form => {
    setCopy(null);const result=await request(`/books/copies/${form.get('copy')}`,{token});setCopy(result.data);
  }}>{copyField}</ActionForm></section>
  {copy && <section className="panel desk-form-panel result-panel"><CopySummary copy={copy}/>{!copy.is_written_off && <><h3>Оформить списание</h3>{copy.active_loan && <p className="notice">Экземпляр находится на руках. При утрате активная выдача будет закрыта как утраченная; для других причин сначала оформите возврат.</p>}<ActionForm key={copy.id} label="Списать экземпляр" onSubmit={async form => {
    await request(`/books/${copy.book.id}/write-off`,{token,body:{copy_id:copy.id,reason:form.get('reason')}});
    setCopy({...copy,is_written_off:true,write_off_reason:form.get('reason'),active_loan:null});changed();return 'Экземпляр списан.';
  }}><label>Причина<select name="reason" required>{Object.entries(reasons).filter(([value]) => !copy.active_loan || value==='lost').map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label><label className="check"><input type="checkbox" required/>Подтверждаю списание экземпляра № {copy.id}</label></ActionForm></>}</section>}
  </div>;
}

function Attention({ token, revision }) {
  const overdue=useData('/loans?status=active&overdue=true&limit=5',token,revision);
  return <section className="panel attention-panel"><div className="section-heading"><h2>Требуют внимания</h2><span className="badge late">Просрочки</span></div><Feedback state={overdue} empty="Просроченных выдач нет."/>{overdue.result?.data.length>0 && <><ul className="attention-list">{overdue.result.data.map(loan => <li key={loan.id}><div><strong>{loan.book.title}</strong><p>{loan.reader.name} · билет № {loan.reader.reader_card || '—'}</p><p className="muted">Инв. № {loan.copy_id} · до {date(loan.due_date)}</p></div><div className="attention-action"><span className="badge late">{loan.overdue_days} дн.</span><RouteLink to={`/staff/return?copy=${loan.copy_id}`}>Принять возврат</RouteLink></div></li>)}</ul><RouteLink className="desk-text-link" to="/staff/journal?status=active&overdue=true">Все просроченные выдачи</RouteLink></>}</section>;
}

function StaffOverview({ token, revision, changed }) {
  const [operation,setOperation]=useState('issue');
  const active=useData('/loans?status=active&limit=1',token,revision), overdue=useData('/loans?status=active&overdue=true&limit=1',token,revision), books=useData('/books/manage?written_off=false&limit=1',token,revision);
  const tabs=[['issue','Выдать книгу'],['return','Принять возврат'],['reader','Найти читателя'],['inventory','Найти экземпляр']];
  return <>
    <section className="desk-metrics" aria-label="Состояние библиотеки">{[[active,'На руках','/staff/journal?status=active'],[overdue,'Просрочено','/staff/journal?status=active&overdue=true'],[books,'Изданий в фонде','/catalog']].map(([stat,label,to]) => <RouteLink key={label} to={to} className="desk-metric"><span>{label}</span><strong>{stat.result?.total ?? '—'}</strong>{stat.error && <small role="alert">Данные недоступны</small>}</RouteLink>)}</section>
    <div className="desk-columns"><section className="panel operations-panel"><div className="section-heading"><div><p className="desk-eyebrow">Обслуживание читателей</p><h2>Оформить операцию</h2></div></div><div className="operation-tabs" role="group" aria-label="Выбор операции">{tabs.map(([value,label]) => <button key={value} type="button" className={operation===value?'selected':''} aria-pressed={operation===value} onClick={() => setOperation(value)}>{label}</button>)}</div><div className="operation-content" key={operation}>{['issue','return'].includes(operation) ? <Circulation token={token} changed={changed} issuing={operation==='issue'} embedded/> : operation==='reader' ? <Readers token={token} revision={revision} embedded/> : <Inventory token={token} embedded/>}</div></section><div className="desk-right"><Attention token={token} revision={revision}/><section className="panel fund-panel"><p className="desk-eyebrow">Работа с фондом</p><h2>Учёт экземпляров</h2><p className="muted">Проверка наличия и списание книг — в рабочем пространстве библиотекаря.</p><div className="book-actions"><RouteLink className="button secondary" to="/staff/inventory">Проверить экземпляр</RouteLink><RouteLink className="button secondary" to="/staff/write-off">Оформить списание</RouteLink></div></section></div></div>
  </>;
}

export function Staff({ token, route, revision, changed, user }) {
  const overview=route==='/staff';
  const title=overview?'Рабочий стол библиотекаря':staffLinks.find(([path])=>path===route)?.[1];
  const today=new Intl.DateTimeFormat('ru-RU',{day:'numeric',month:'long',weekday:'long',timeZone:'Europe/Moscow'}).format(new Date());
  return <div className="librarian-desk"><header className="desk-heading"><div><p className="desk-eyebrow">Библиотека № 17 · {user?.name || 'Библиотекарь'}</p><h1>{title}</h1><p>{overview?'Выдавайте книги, принимайте возвраты и следите за фондом.':staffCopy[route]}</p></div><span className="desk-date">{today}</span></header>
    {overview && <StaffOverview token={token} revision={revision} changed={changed}/>}
    {route==='/staff/issue' && <Circulation token={token} changed={changed} issuing/>}
    {route==='/staff/return' && <Circulation token={token} changed={changed}/>}
    {route==='/staff/readers' && <Readers token={token} revision={revision}/>}
    {route==='/staff/inventory' && <Inventory token={token}/>}
    {route==='/staff/write-off' && <WriteOff token={token} changed={changed}/>}
    {route==='/staff/journal' && <section className="panel desk-journal"><LoanList endpoint="/loans" token={token} revision={revision} librarian/></section>}
  </div>;
}
