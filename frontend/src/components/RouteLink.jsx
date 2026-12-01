export function RouteLink({ to, children, ...attributes }) {
  return <a {...attributes} href={to}>{children}</a>;
}
