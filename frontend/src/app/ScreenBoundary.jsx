import { Component } from 'react';

export class ScreenBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return <section className="panel">
      <h1>Не удалось открыть страницу</h1>
      <button onClick={() => this.setState({ failed: false })}>Повторить</button>
    </section>;
  }
}
