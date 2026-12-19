import { useEffect, useState } from 'react'
import { api, download } from '../api.js'
import { daysAgo, fmtDate, isoDate, STATUS } from '../utils.js'

// Журнал прошедших пар + UC-4 «Сформировать и экспортировать отчёт».
// Староста видит свою группу, преподаватель свои пары, учебный отдел всё. Фильтрует сервер, не мы
export default function Journal({ user, onEdit }) {
  const [from, setFrom] = useState(daysAgo(30))
  const [to, setTo] = useState(isoDate())
  const [lessons, setLessons] = useState([])
  const [opened, setOpened] = useState(null) // раскрытое занятие с отметками
  const [error, setError] = useState('')

  useEffect(() => {
    setError('')
    api(`/attendance/lessons?date_from=${from}&date_to=${to}`).then(setLessons).catch(e => setError(e.message))
  }, [from, to])

  async function toggle(l) {
    if (opened?.id === l.id) return setOpened(null)
    setOpened(await api(`/attendance/lessons/${l.id}`))
  }

  // П9: исправлять можно 3 дня (то же число, что EDIT_WINDOW_DAYS на сервере)
  const editable = l => onEdit && l.date >= daysAgo(3)

  return (
    <section>
      <div className="card filters">
        <label>С<input type="date" value={from} max={to} onChange={e => setFrom(e.target.value)} /></label>
        <label>По<input type="date" value={to} min={from} onChange={e => setTo(e.target.value)} /></label>
        <button className="primary" onClick={() => download(`/reports/attendance.xlsx?date_from=${from}&date_to=${to}`).catch(e => setError(e.message))}>
          ⬇ Отчёт в Excel
        </button>
      </div>

      {error && <div className="error">{error}</div>}
      {!lessons.length && <p className="empty">За этот период отметок нет</p>}

      {lessons.map(l => (
        <div key={l.id} className="card lesson">
          <div className="lesson-row" onClick={() => toggle(l)}>
            <div>
              <b>{l.discipline}</b> <span className="muted">· {l.kind}</span>
              <div className="muted small">
                {fmtDate(l.date)}, {l.pair_number} пара
                {user.role !== 'starosta' && ` · ${l.group_name}`}
                {l.teacher_name && ` · ${l.teacher_name}`}
              </div>
            </div>
            <div className="ratio" title="были / всего">
              {/* полоска сразу показывает, насколько пустой была аудитория */}
              <div className="bar"><i style={{ width: `${l.total ? (100 * l.present) / l.total : 0}%` }} /></div>
              {l.present}/{l.total}
            </div>
          </div>
          {opened?.id === l.id && (
            <div className="marks">
              {opened.marks.map(m => (
                <div key={m.student_id} className={`mark ${m.status}`}>
                  <span>{m.student_name}</span>
                  <span>{STATUS[m.status].label}{m.reason && ` · ${m.reason}`}</span>
                </div>
              ))}
              {editable(l) && <button onClick={() => onEdit(l)}>Исправить отметку</button>}
            </div>
          )}
        </div>
      ))}
    </section>
  )
}
