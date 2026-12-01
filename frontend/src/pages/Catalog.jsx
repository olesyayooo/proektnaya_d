import { useState } from 'react';
import { query } from '../lib/api';
import { pageSize } from '../lib/format';
import { useData } from '../hooks/useData';
import { Feedback, Pagination } from '../components/Feedback';
import { BookCard } from '../components/BookCard';

export function Catalog({ initialSearch, token, librarian, revision }) {
  const [search, setSearch] = useState(initialSearch);
  const [available, setAvailable] = useState(false);
  const [skip, setSkip] = useState(0);
  const params = query({ search: search.trim(), available: available || '', skip, limit: pageSize });
  const state = useData(`/books${librarian ? '/manage' : ''}?${params}`, token, revision);
  return <>
    <div className="section-heading"><h1>Каталог книг</h1>{state.result && <span>Найдено: {state.result.total}</span>}</div>
    <div className="filters">
      <label className="search"><span>Поиск по каталогу</span><input type="search" placeholder="Название книги или автор" maxLength={300} value={search} onChange={event => { setSearch(event.target.value); setSkip(0); }}/></label>
      <label className="check"><input type="checkbox" checked={available} onChange={event => { setAvailable(event.target.checked); setSkip(0); }}/> Только в наличии</label>
    </div>
    <Feedback state={state} empty="По вашему запросу книги не найдены."/>
    <div className="catalog">{state.result?.data.map(book => <BookCard key={book.id} book={book}/>)}</div>
    {state.result && <Pagination skip={skip} total={state.result.total} setSkip={setSkip}/>}
  </>;
}
