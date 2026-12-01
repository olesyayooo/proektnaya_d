import { useState } from 'react';

export function ActionForm({ children, label, onSubmit }) {
  const [state, setState] = useState({});
  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setState({ pending: true });
    try {
      setState({ message: await onSubmit(new FormData(form)) });
    } catch (error) {
      setState({ error: error.message });
    }
  }
  return <form onSubmit={submit} className="action-form">
    {children}
    <button disabled={state.pending}>{state.pending ? 'Подождите…' : label}</button>
    {state.error && <p role="alert" className="notice error">{state.error}</p>}
    {state.message && <p role="status" className="notice">{state.message}</p>}
  </form>;
}
