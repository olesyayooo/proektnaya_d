import { useEffect, useState } from 'react';
import { RouteLink } from '../components/RouteLink';
import { request } from '../lib/api';
import { date, reasons } from '../lib/format';
import { useData } from '../hooks/useData';
import { Feedback } from '../components/Feedback';
import { ActionForm } from '../components/ActionForm';
import { Cover } from '../components/BookCover';

function EditionForm({ book, token, changed, close }) {
  return <section className="panel edition-editor" id="edition-editor" aria-labelledby="edition-editor-title">
    <div className="section-heading"><h2 id="edition-editor-title">Сведения об издании</h2><button className="secondary" type="button" onClick={close}>Закрыть</button></div>
    <p className="muted">ISBN берите с обложки или выходных данных именно этого издания. Пустое поле означает, что номер пока неизвестен.</p>
    <ActionForm label="Сохранить сведения" onSubmit={async form => {
      await request(`/books/${book.id}/edition`, { token, method: 'PATCH', body: {
        title: form.get('title'), author: form.get('author'), publisher: form.get('publisher'),
        publication_year: Number(form.get('year')), isbn: form.get('isbn').trim() || null,
        page_count: form.get('pages') ? Number(form.get('pages')) : null,
      } });
      changed();
      return 'Сведения сохранены.';
    }}>
      <label>Название<input name="title" defaultValue={book.title} maxLength="500" required/></label>
      <label>Автор<input name="author" defaultValue={book.author} maxLength="300" required/></label>
      <div className="edition-fields"><label>Издательство<input name="publisher" defaultValue={book.publisher} maxLength="300" required/></label><label>Год издания<input name="year" type="number" min="1" max="9999" defaultValue={book.publication_year} required/></label></div>
      <div className="edition-fields"><label>ISBN<input name="isbn" defaultValue={book.isbn || ''} maxLength="32" placeholder="ISBN-10 или ISBN-13" aria-describedby="isbn-help"/></label><label>Количество страниц<input name="pages" type="number" min="1" defaultValue={book.page_count || ''}/></label></div>
      <p className="muted" id="isbn-help">Дефисы и пробелы в номере допустимы.</p>
    </ActionForm>
  </section>;
}

export function BookDetails({ id, token, librarian, revision, changed }) {
  const [retry, setRetry] = useState(0), [editing, setEditing] = useState(false), [copyFilter, setCopyFilter] = useState('all');
  const state = useData(`/books/${id}`, token, `${revision}:${retry}`, true);
  const book = state.result?.data;
  useEffect(() => { const previous = document.title; if (book) document.title = `${book.title} — Библиотека № 17`; return () => { document.title = previous; }; }, [book?.title]);
  const loans = new Map((book?.active_loans || []).map(loan => [loan.copy_id, loan]));
  const copies = book?.copies || [];
  const copyStatus = copy => copy.is_written_off ? 'off' : loans.has(copy.id) ? 'loan' : 'free';
  const shown = copies.filter(copy => copyFilter === 'all' || copyStatus(copy) === copyFilter);
  const issued = Math.max(0, (book?.total_copies || 0) - (book?.available_copies || 0));
  return <article className="book-page">
    <nav className="book-breadcrumbs" aria-label="Хлебные крошки"><RouteLink to="/catalog">Каталог книг</RouteLink><span aria-hidden="true">/</span><span>{book?.title || 'Книга'}</span></nav>
    <Feedback state={state}/>
    {state.error && <div className="book-actions"><button onClick={() => setRetry(value => value + 1)}>Попробовать ещё раз</button><RouteLink className="button secondary" to="/catalog">Вернуться в каталог</RouteLink></div>}
    {book && <>
      <section className="book-hero panel" aria-labelledby="book-title"><div className="book-art"><Cover book={book}/><p className="muted">Условная обложка издания</p></div><div className="book-summary">
        <p className="book-eyebrow">Библиотека № 17 · Карточка издания</p>
        <h1 id="book-title">{book.title}</h1><p className="book-author">{book.author}</p>
        <p className="book-edition-line">{book.publisher} · {book.publication_year}{book.page_count ? ` · ${book.page_count} стр.` : ''}</p>
        <span className={`badge ${book.available ? 'available' : 'unavailable'}`}>{book.available ? 'Есть в библиотеке' : 'Нет свободных экземпляров'}</span>
        <p className="availability-copy">{book.available ? `Сейчас доступно: ${book.available_copies} из ${book.total_copies} экземпляров в фонде.` : book.total_copies ? 'Все экземпляры сейчас на руках. Наличие изменится после возврата.' : 'Действующих экземпляров этого издания в фонде нет.'}</p>
        <div className="book-actions"><a className="button" href={librarian ? '#book-copies' : '#book-availability'}>{librarian ? 'Посмотреть экземпляры' : 'Как получить книгу'}</a>{librarian && <button className="secondary" onClick={() => setEditing(value => !value)} aria-expanded={editing} aria-controls="edition-editor">{editing ? 'Закрыть редактирование' : 'Редактировать сведения'}</button>}</div>
      </div></section>
      <div className="book-content-grid"><section className="panel book-facts" aria-labelledby="book-facts-title"><h2 id="book-facts-title">Об издании</h2>
        <dl><div><dt>Автор</dt><dd>{book.author}</dd></div><div><dt>Издательство</dt><dd>{book.publisher}</dd></div><div><dt>Год издания</dt><dd>{book.publication_year}</dd></div><div><dt>Страниц</dt><dd>{book.page_count || 'Не указано'}</dd></div><div><dt>ISBN</dt><dd>{book.isbn || 'Не указан'}</dd></div></dl>
        {!book.isbn && <p className="notice">ISBN не заполнен для этого издания.{librarian ? ' Укажите номер в форме редактирования по выходным данным книги.' : 'Сведения об издании уточняются.'}</p>}
      </section><aside className="panel book-availability" id="book-availability"><h2>Наличие в библиотеке</h2><dl className="availability-counts"><div><dt>Свободно</dt><dd>{book.available_copies}</dd></div><div><dt>На руках</dt><dd>{issued}</dd></div><div><dt>В фонде</dt><dd>{book.total_copies}</dd></div>{librarian && <div><dt>Списано</dt><dd>{book.written_off_copies}</dd></div>}</dl><h3>Как получить книгу</h3><p>Обратитесь к библиотекарю с читательским билетом. Выдача оформляется для конкретного экземпляра.</p><p className="muted">Онлайн-бронирование не предусмотрено.</p><RouteLink to={librarian ? '/staff/issue' : token ? '/reader/loans' : '/login'} className="button secondary">{librarian ? 'Оформить выдачу' : token ? 'Мои выдачи' : 'Войти в кабинет'}</RouteLink></aside></div>
      {librarian && editing && <EditionForm key={book.id} book={book} token={token} changed={changed} close={() => setEditing(false)}/>}
      {librarian && <section className="panel book-copies" id="book-copies"><div className="section-heading"><div><h2>Экземпляры издания</h2><p className="muted">Наличие, сроки возврата и действия с экземплярами издания.</p></div><label>Показать<select value={copyFilter} onChange={event => setCopyFilter(event.target.value)}><option value="all">Все экземпляры</option><option value="free">В наличии</option><option value="loan">На руках</option><option value="off">Списанные</option></select></label></div>
        {shown.length ? <div className="copy-table-wrap"><table className="copy-table"><caption className="sr-only">Экземпляры книги {book.title}</caption><thead><tr><th scope="col">Инвентарный номер</th><th scope="col">Статус</th><th scope="col">Срок возврата / причина</th><th scope="col">Действие</th></tr></thead><tbody>{shown.map(copy => { const loan = loans.get(copy.id);return <tr key={copy.id}><th scope="row">№ {copy.id}</th><td><span className={`badge ${copy.is_written_off ? 'unavailable' : loan?.overdue ? 'late' : loan ? '' : 'available'}`}>{copy.is_written_off ? 'Списан' : loan?.overdue ? 'Просрочен' : loan ? 'На руках' : 'В наличии'}</span></td><td>{copy.is_written_off ? reasons[copy.write_off_reason] || 'Не указана' : loan ? date(loan.due_date) : '—'}</td><td>{copy.is_written_off ? '—' : <RouteLink to={loan ? `/staff/return?copy=${copy.id}` : `/staff/issue?copy=${copy.id}`}>{loan ? 'Оформить возврат' : 'Выдать экземпляр'}</RouteLink>}</td></tr>;})}</tbody></table></div> : <p className="notice">Экземпляров с выбранным статусом нет.</p>}

      </section>}
    </>}
  </article>;
}
