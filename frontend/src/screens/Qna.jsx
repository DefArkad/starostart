import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { fmtDate } from '../utils.js'

// UC-3 (староста публикует) + UC-5 (студент читает).
// Цель: меньше одинаковых вопросов в чате группы
export default function Qna({ canEdit }) {
  const [items, setItems] = useState([])
  const [query, setQuery] = useState('')
  const [form, setForm] = useState({ question: '', answer: '' })
  const [error, setError] = useState('')

  const load = () => api('/qna').then(setItems).catch(e => setError(e.message))
  useEffect(() => { load() }, [])

  async function create(e) {
    e.preventDefault()
    setError('')
    try {
      await api('/qna', { method: 'POST', body: form })
      setForm({ question: '', answer: '' })
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function remove(id) {
    if (!confirm('Удалить вопрос?')) return
    await api(`/qna/${id}`, { method: 'DELETE' }).catch(e => setError(e.message))
    load()
  }

  // поиск прямо в браузере: вопросов у группы десятки, не тысячи
  const q = query.trim().toLowerCase()
  const shown = q ? items.filter(i => (i.question + ' ' + i.answer).toLowerCase().includes(q)) : items

  return (
    <section>
      {canEdit && (
        <form className="card" onSubmit={create}>
          <h3>Ответить на частый вопрос</h3>
          <label>Вопрос<input value={form.question} onChange={e => setForm({ ...form, question: e.target.value })} required /></label>
          <label>Ответ<textarea rows={3} value={form.answer} onChange={e => setForm({ ...form, answer: e.target.value })} required /></label>
          <button className="primary">Опубликовать</button>
        </form>
      )}

      {error && <div className="error">{error}</div>}
      {items.length > 3 && <input className="search" placeholder="Поиск по вопросам…" value={query} onChange={e => setQuery(e.target.value)} />}
      {!shown.length && <p className="empty">{q ? 'Ничего не нашлось' : 'Вопросов пока нет'}</p>}

      {shown.map(i => (
        <details key={i.id} className="card qna">
          <summary>{i.question}</summary>
          <p>{i.answer}</p>
          <div className="muted small">
            {fmtDate(i.published_at)}
            {canEdit && <button className="link danger" onClick={() => remove(i.id)}>удалить</button>}
          </div>
        </details>
      ))}
    </section>
  )
}
