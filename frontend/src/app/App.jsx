import { ScreenBoundary } from './ScreenBoundary';
import { RouteLink } from '../components/RouteLink';
import { useState } from 'react';
import { Mark } from '../components/Mark';
import { useSession } from '../hooks/useSession';
import { BookDetails } from '../pages/BookDetails';
import { Catalog } from '../pages/Catalog';
import { Home } from '../pages/Home';
import { Login } from '../pages/Login';
import { Reader } from '../pages/Reader';
import { Staff } from '../pages/Staff';
import { navigate, staffLinks, currentAddress } from './routes';

const readerLinks = [['/reader', 'Мой билет'], ['/reader/loans', 'Мои выдачи']];

function NavLink({ path, current, children }) {
  return <RouteLink to={path} aria-current={current ? 'page' : undefined}>{children}</RouteLink>;
}

function Header({ route, user, librarian, logout }) {
  return <header><div className="wrap topbar">
    <RouteLink to="/" className="brand"><span><Mark/></span> Библиотека № 17</RouteLink>
    <nav aria-label="Основная навигация">
      <NavLink path="/" current={route === '/'}>Главная</NavLink>
      <NavLink path="/catalog" current={route.startsWith('/catalog')}>Каталог</NavLink>
      {user && <NavLink path={librarian ? '/staff' : '/reader'} current={route.startsWith(librarian ? '/staff' : '/reader')}>
        {librarian ? 'Рабочий стол' : 'Мой кабинет'}
      </NavLink>}
      {user ? <button className="account" onClick={logout}>Выйти</button> : <RouteLink className="account" to="/login">Войти</RouteLink>}
    </nav>
  </div></header>;
}

export function App() {
  const address = currentAddress();
  const [route, searchParams] = address.split('?', 2);
  const initialSearch = new URLSearchParams(searchParams).get('search')?.slice(0, 300) || '';
  const { token, user, pending, error, login, logout } = useSession();
  const [revision, setRevision] = useState(0);
  const librarian = user?.role === 'librarian';
  const staff = staffLinks.some(([path]) => path === route);
  const reader = readerLinks.some(([path]) => path === route);
  const book = route.match(/^\/catalog\/([0-9a-f-]{36})$/i)?.[1];
  const changed = () => setRevision(value => value + 1);

  function signIn(nextToken, nextUser) {
    login(nextToken, nextUser);
    navigate(nextUser.role === 'librarian' ? '/staff' : '/reader');
  }

  let content;
  if ((staff || reader) && pending) content = <p role="status">Загрузка кабинета…</p>;
  else if ((staff || reader) && !user) content = <Login onLogin={signIn}/>;
  else if ((staff && !librarian) || (reader && librarian)) {
    content = <><h1>Доступ ограничен</h1><RouteLink className="button" to={librarian ? '/staff' : '/reader'}>В мой кабинет</RouteLink></>;
  } else if (staff) content = <Staff route={route} token={token} revision={revision} changed={changed} user={user}/>;
  else if (reader) content = <Reader route={route} user={user} token={token}/>;
  else if (route === '/') content = <Home/>;
  else if (route === '/login') content = <Login onLogin={signIn}/>;
  else if (route === '/catalog') content = <Catalog initialSearch={initialSearch} token={token} librarian={librarian} revision={revision}/>;
  else if (book) content = <BookDetails key={book} id={book} token={token} librarian={librarian} revision={revision} changed={changed}/>;
  else content = <><h1>Страница не найдена</h1><RouteLink className="button" to="/">На главную</RouteLink></>;

  const sectionLinks = staff && librarian ? staffLinks : reader && user && !librarian ? readerLinks : null;
  return <>
    <Header route={route} user={user} librarian={librarian} logout={() => { logout(); navigate('/'); }}/>
    <main className={`wrap ${staff && librarian ? 'staff-workspace' : sectionLinks ? 'workspace' : ''}`}>
      {sectionLinks && <nav className={staff && librarian ? "desk-nav" : "side-nav"} aria-label={staff ? 'Разделы рабочего стола' : 'Разделы кабинета'}>
        {sectionLinks.map(([path, label]) => <NavLink key={path} path={path} current={route === path}>{label}</NavLink>)}
      </nav>}
      <div className="page">
        {error && <p role="alert" className="notice error">{error}</p>}
        <ScreenBoundary key={address}>{content}</ScreenBoundary>
      </div>
    </main>
    <footer><div className="wrap">Библиотека № 17</div></footer>
  </>;
}
