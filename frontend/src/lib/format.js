export const pageSize = 12;
export const statuses = { active: 'На руках', returned: 'Возвращена', lost: 'Утрачена' };
export const reasons = { lost: 'Утрата', damaged: 'Повреждение', outdated: 'Устаревшее издание' };
export const date = value => value ? value.slice(0, 10).split('-').reverse().join('.') : '—';
