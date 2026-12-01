import { request } from '../lib/api';
import { ActionForm } from '../components/ActionForm';

export function Login({ onLogin }) {
  return <section className="panel login">
    <h1>Вход в библиотеку</h1>
    <ActionForm label="Войти" onSubmit={async form => {
      const body = { email: form.get('email'), password: form.get('password') };
      const { data } = await request('/auth/login', { body });
      const { data: user } = await request('/auth/me', { token: data.token });
      onLogin(data.token, user);
    }}>
      <label>Электронная почта<input name="email" type="email" autoComplete="username" required/></label>
      <label>Пароль<input name="password" type="password" minLength={8} autoComplete="current-password" required/></label>
    </ActionForm>
  </section>;
}
