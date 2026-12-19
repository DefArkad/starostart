// Единственная дверь сайта к серверу (ПЗ5, связь 5: JSON по HTTPS).
// В базу сайт не ходит никогда, только сюда.

const TOKEN_KEY = 'sh_token'

export const auth = {
  get token() { return localStorage.getItem(TOKEN_KEY) },
  set token(t) { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY) },
}

// Отдельный тип ошибки: «нет сети» и «сервер сказал нет» обрабатываем по-разному (UC-1, 3а)
export class NetworkError extends Error {}

export async function api(path, { method = 'GET', body, raw = false } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`

  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new NetworkError('Нет связи с сервером')
  }

  if (res.status === 401 && path !== '/auth/login') {
    auth.token = null
    window.dispatchEvent(new Event('sh:logout')) // токен протух, App сам покажет вход
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(humanize(data.detail) || `Ошибка ${res.status}`)
  }
  if (raw) return res
  return res.status === 204 ? null : res.json()
}

// FastAPI отдаёт ошибки валидации массивом, превращаем в одну понятную строку
function humanize(detail) {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map(d => d.msg).join('; ')
  return String(detail)
}

// Скачать файл с токеном: обычная ссылка <a href> токен не отправит
export async function download(path) {
  const res = await api(path, { raw: true })
  const cd = res.headers.get('Content-Disposition') || ''
  const name = decodeURIComponent(cd.match(/filename\*=UTF-8''(.+)$/)?.[1] || 'report.xlsx')
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
