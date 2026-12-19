// Мелочи, которые нужны на нескольких экранах

export const ROLE_NAMES = {
  starosta: 'Староста',
  student: 'Студент',
  teacher: 'Преподаватель',
  admin: 'Учебный отдел',
}

export const STATUS = {
  present: { label: 'Был', short: '+' },
  absent: { label: 'Нет', short: 'н' },
  excused: { label: 'Уваж.', short: 'у' },
}

// Дата в формате YYYY-MM-DD по местному времени. toISOString() дал бы UTC и после полуночи вчерашний день
export function isoDate(d = new Date()) {
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function daysAgo(n) {
  const d = new Date()
  d.setDate(d.getDate() - n)
  return isoDate(d)
}

export const fmtDate = s => new Date(s).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
export const fmtDateTime = s =>
  new Date(s).toLocaleString('ru-RU', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })

// Расписание звонков РТУ МИРЭА. Угадываем текущую пару, чтобы старосте не выбирать её руками (НФТ 4)
const PAIR_STARTS = ['09:00', '10:40', '12:40', '14:20', '16:20', '18:00', '19:40']

export function currentPair(now = new Date()) {
  const minutes = now.getHours() * 60 + now.getMinutes()
  let pair = 1
  PAIR_STARTS.forEach((t, i) => {
    const [h, m] = t.split(':').map(Number)
    if (minutes >= h * 60 + m - 10) pair = i + 1 // за 10 минут до начала уже считаем, что идёт эта пара
  })
  return pair
}

// «через 2 дня», «через 5 ч», «просрочен»
export function timeLeft(due) {
  const ms = new Date(due) - new Date()
  if (ms < 0) return 'срок прошёл'
  const h = Math.floor(ms / 36e5)
  if (h < 1) return 'меньше часа!'
  if (h < 24) return `через ${h} ч`
  const d = Math.floor(h / 24)
  return `через ${d} ${plural(d, 'день', 'дня', 'дней')}`
}

export function plural(n, one, few, many) {
  const m10 = n % 10, m100 = n % 100
  if (m10 === 1 && m100 !== 11) return one
  if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few
  return many
}
