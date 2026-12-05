import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { fmtDateTime, timeLeft } from '../utils.js'

// UC-2 (староста создаёт) + UC-5 (студент смотрит). Один экран, кнопки по роли
export default function Deadlines({ canEdit }) {
  const [items, setItems] = useState([])
  const [error, setError] = useState('')
  const [form, setForm] = useState({ discipline: '', task: '', due_at: '' })
  const [open, setOpen] = useState(false)

  const load = () => api('/deadlines').then(setItems).catch(e => setError(e.message))
  useEffect(() => { load() }, [])

  async function create(e) {
    e.preventDefault()
    setError('')
    try {
      // datetime-local отдаёт местное время без зоны, сервер хранит так же
      await api('/deadlines', { method: 'POST', body: form })
      setForm({ discipline: '', task: '', due_at: '' })
      setOpen(false)
      load()
    } catch (err) {
      setError(err.message) // например, 2а: дата в прошлом
    }
  }

  async function remove(id) {
    if (!confirm('Удалить дедлайн?')) return
    await api(`/deadlines/${id}`, { method: 'DELETE' }).catch(e => setError(e.message))
    load()
  }

  return (
    <section>
      {canEdit && (open ? (
        <form className="card" onSubmit={create}>
          <h3>Новый дедлайн</h3>
          <label>Предмет<input value={form.discipline} onChange={e => setForm({ ...form, discipline: e.target.value })} required /></label>
          <label>Что сдать<textarea rows={3} value={form.task} onChange={e => setForm({ ...form, task: e.target.value })} required /></label>
          <label>Срок<input type="datetime-local" value={form.due_at} onChange={e => setForm({ ...form, due_at: e.target.value })} required /></label>
          <div className="row">
            <button className="primary">Опубликовать для группы</button>
            <button type="button" onClick={() => setOpen(false)}>Отмена</button>
          </div>
        </form>
      ) : (
        <button className="primary add" onClick={() => setOpen(true)}>+ Новый дедлайн</button>
      ))}

      {error && <div className="error">{error}</div>}
      {!items.length && <p className="empty">Дедлайнов нет. Можно выдохнуть 🌿</p>}

      {items.map(d => (
        <article key={d.id} className={`card deadline ${d.is_overdue ? 'overdue' : ''} ${urgent(d) ? 'urgent' : ''}`}>
          <div className="deadline-top">
            <span className="tag">{d.discipline}</span>
            {/* «Новое» вместо push-уведомлений: студент видит свежее, когда заходит (ПЗ4–5) */}
            {d.is_new && <span className="tag new">новое</span>}
            <span className="left">{timeLeft(d.due_at)}</span>
          </div>
          <p className="task">{d.task}</p>
          <div className="muted small">до {fmtDateTime(d.due_at)}</div>
          {canEdit && <button className="link danger" onClick={() => remove(d.id)}>удалить</button>}
        </article>
      ))}
    </section>
  )
}

const urgent = d => !d.is_overdue && new Date(d.due_at) - new Date() < 48 * 36e5 // меньше двух суток: подсвечиваем
