import { RouteLink } from '../components/RouteLink';
import { LoanList } from '../components/LoanList';

export function Reader({ user, token, route }) {
  if (route === '/reader/loans') {
    return <><h1>Мои выдачи</h1><LoanList endpoint="/loans/me" token={token}/></>;
  }
  return <>
    <h1>Кабинет читателя</h1>
    <div className="reader-grid">
      <section className="reader-card">
        <p>Читательский билет</p>
        <h2>{user.name}</h2>
        <p className="reader-number">{user.reader_card ? `№ ${user.reader_card}` : 'Номер не присвоен'}</p>
      </section>
      <section className="panel">
        <h2>Мои выдачи</h2>
        <p>Проверьте сроки возврата и историю книг, которые вы брали.</p>
        <RouteLink className="button" to="/reader/loans">Открыть историю</RouteLink>
      </section>
    </div>
  </>;
}
