import { useState } from 'react'
import { api, auth } from '../api.js'

// Вход по своему логину и паролю, без Google/VK: работает без VPN (НФТ 1)
export default function Login({ onLogin }) {
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { token, user } = await api('/auth/login', { method: 'POST', body: { login, password } })
      auth.token = token
      onLogin(user)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  // подсказка для защиты: в демо-базе пароль совпадает с логином
  const demo = ['starosta', 'student', 'teacher', 'admin']

  return (
    <div className="login">
      <form className="card" onSubmit={submit}>
        <div className="brand big">Староста<span>Хелпер</span></div>
        <p className="muted">Отметки, дедлайны и ответы на вопросы группы в одном месте</p>
        <label>Логин<input value={login} onChange={e => setLogin(e.target.value)} autoFocus autoComplete="username" /></label>
        <label>Пароль<input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" /></label>
        {error && <div className="error">{error}</div>}
        <button className="primary" disabled={busy || !login || !password}>{busy ? 'Входим…' : 'Войти'}</button>
        <div className="demo">
          Демо: {demo.map(d => (
            <button type="button" key={d} className="link" onClick={() => { setLogin(d); setPassword(d) }}>{d}</button>
          ))}
        </div>
      </form>
    </div>
  )
}
