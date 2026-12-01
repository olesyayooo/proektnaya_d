import { RouteLink } from './RouteLink';
import { Cover } from './BookCover';

export function BookCard({ book }) {
  return <article className="book">
    <RouteLink className="book-link" to={`/catalog/${book.id}`}>
      <Cover book={book}/>
      <div className="book-info">
        <h3>{book.title}</h3>
        <p className="muted">{book.author}</p>
        <span className={`badge ${book.available ? 'available' : 'muted'}`}>
          {book.available ? `В наличии · ${book.available_copies}` : 'Нет в наличии'}
        </span>
      </div>
    </RouteLink>
  </article>;
}
