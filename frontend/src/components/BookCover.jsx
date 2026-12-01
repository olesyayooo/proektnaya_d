export function Cover({ book }) {
  const color = [...book.title].reduce((sum, char) => sum + char.charCodeAt(0), 0) % 6;
  return <div className={`cover cover-${color}`} aria-hidden="true">
    <div className="jacket"><span>{book.author}</span><strong>{book.title}</strong><span className="ornament">✦</span></div>
  </div>;
}
