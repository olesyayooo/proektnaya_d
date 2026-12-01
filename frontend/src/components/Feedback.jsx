import { pageSize } from '../lib/format';

export function Feedback({ state, empty = 'Ничего не найдено.' }) {
  if (state.loading) return <p role="status" className="notice">Загрузка…</p>;
  if (state.error) return <p role="alert" className="notice error">{state.error}</p>;
  if (Array.isArray(state.result.data) && !state.result.data.length) return <p className="notice">{empty}</p>;
  return null;
}

export function Pagination({ skip, total, setSkip }) {
  if (total <= pageSize) return null;
  return <nav className="pagination" aria-label="Страницы результатов">
    <button className="secondary" disabled={!skip} onClick={() => setSkip(skip - pageSize)}>Назад</button>
    <span>{skip + 1}–{Math.min(skip + pageSize, total)} из {total}</span>
    <button className="secondary" disabled={skip + pageSize >= total} onClick={() => setSkip(skip + pageSize)}>Далее</button>
  </nav>;
}
