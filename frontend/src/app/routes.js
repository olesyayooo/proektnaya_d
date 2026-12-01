export function currentAddress() {
  const { hash, pathname, search } = window.location;
  if (hash.startsWith('#/')) return hash.slice(1);
  return pathname === '/index.html' ? '/' + search : pathname + search;
}

export function navigate(path) {
  window.location.assign(path);
}

export const staffLinks = [
  ['/staff', 'Рабочий стол'],
  ['/staff/issue', 'Выдача'],
  ['/staff/return', 'Возврат'],
  ['/staff/readers', 'Читатели'],
  ['/staff/inventory', 'Экземпляры'],
  ['/staff/write-off', 'Списание'],
  ['/staff/journal', 'Журнал выдач'],
];
