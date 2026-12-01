import { useData } from '../hooks/useData';
import { BookCard } from '../components/BookCard';
import { Feedback } from '../components/Feedback';

export function Home() {
  const state = useData('/books?available=true&limit=6');

  return <>
    <section className="home-intro">
      <h1>Библиотека № 17</h1>
      <p>Поиск книг по названию или автору</p>
      <form className="home-search" role="search" aria-label="Поиск по каталогу" action="/catalog" method="get">
        <div className="search-field">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" aria-hidden="true">
            <circle cx="10.5" cy="10.5" r="6" stroke="currentColor" strokeWidth="1.7"/>
            <path d="m15 15 4 4" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"/>
          </svg>
          <input type="search" name="search" aria-label="Название книги или автор" placeholder="Название книги или автор" maxLength={300}/>
        </div>
        <button type="submit">Найти</button>
      </form>
    </section>
    <section className="home-collection">
      <div className="section-heading"><h2>Сейчас в наличии</h2><a href="/catalog">Весь каталог</a></div>
      <Feedback state={state} empty="Сейчас нет книг в наличии."/>
      <div className="catalog">
        {state.result?.data.map(book => <BookCard key={book.id} book={book}/>)}
      </div>
    </section>
  </>;
}
