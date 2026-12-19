import { useEffect, useMemo, useState } from 'react'
import { api, download, NetworkError } from '../api.js'
import { currentPair, isoDate, STATUS } from '../utils.js'

// UC-1 «Отметить посещаемость». НФТ 4: вся группа за ≤ 3 действия.
// Поэтому по умолчанию все «были», пара угадана по часам, предмет запомнен.
// Остаётся: тапнуть отсутствующих → «Сохранить». Готово.

const LAST_DISCIPLINE = 'sh_last_discipline'
const draftKey = user => `sh_draft_${user.id}`

const freshMeta = () => ({
  discipline: localStorage.getItem(LAST_DISCIPLINE) || '',
  date: isoDate(),
  pair_number: currentPair(),
  kind: 'лекция',
  teacher_id: '',
})

export default function MarkAttendance({ user, editLesson, onEdited }) {
  const [students, setStudents] = useState([])
  const [teachers, setTeachers] = useState([])
  const [meta, setMeta] = useState(freshMeta)
  const [marks, setMarks] = useState({}) // { studentId: { status, reason } }
  const [phase, setPhase] = useState('edit') // edit → saving → done | offline
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [restored, setRestored] = useState(false)

  useEffect(() => {
    Promise.all([api('/my-group/students'), api('/teachers')]).then(([s, t]) => {
      setStudents(s)
      setTeachers(t)
      const draft = JSON.parse(localStorage.getItem(draftKey(user)) || 'null')
      if (draft && !editLesson) {
        // 3а: связь пропадала, а черновик пережил даже перезагрузку страницы
        setMeta(draft.meta)
        setMarks(draft.marks)
        setRestored(true)
      } else {
        setMarks(allPresent(s))
      }
    }).catch(e => setError(e.message))
  }, [user]) // eslint-disable-line react-hooks/exhaustive-deps

  // Пришли из журнала исправлять занятие: подтягиваем его отметки
  useEffect(() => {
    if (!editLesson) return
    api(`/attendance/lessons/${editLesson.id}`).then(l => {
      setMeta({ discipline: l.discipline, date: l.date, pair_number: l.pair_number, kind: l.kind, teacher_id: l.teacher_id ?? '' })
      setMarks(prev => ({ ...prev, ...Object.fromEntries(l.marks.map(m => [m.student_id, { status: m.status, reason: m.reason }])) }))
      setPhase('edit')
      onEdited()
    }).catch(e => setError(e.message))
  }, [editLesson]) // eslint-disable-line react-hooks/exhaustive-deps

  // Каждое изменение сразу в черновик. Закрыли вкладку посреди пары? Ничего не потеряно
  useEffect(() => {
    if (phase !== 'done' && students.length) {
      localStorage.setItem(draftKey(user), JSON.stringify({ meta, marks }))
    }
  }, [meta, marks]) // eslint-disable-line react-hooks/exhaustive-deps

  // Сеть вернулась, отправляем черновик сами, без лишних тапов
  useEffect(() => {
    if (phase !== 'offline') return
    const retry = () => save()
    window.addEventListener('online', retry)
    return () => window.removeEventListener('online', retry)
  }, [phase, meta, marks]) // eslint-disable-line react-hooks/exhaustive-deps

  const counts = useMemo(() => {
    const c = { present: 0, absent: 0, excused: 0 }
    Object.values(marks).forEach(m => c[m.status]++)
    return c
  }, [marks])

  const setStatus = (id, status) => setMarks(m => ({ ...m, [id]: { ...m[id], status } }))
  const setReason = (id, reason) => setMarks(m => ({ ...m, [id]: { ...m[id], reason } }))
  const field = key => e => setMeta(m => ({ ...m, [key]: e.target.value }))

  async function save() {
    setError('')
    if (!meta.discipline.trim()) return setError('Укажите дисциплину')
    setPhase('saving')
    const body = {
      ...meta,
      pair_number: Number(meta.pair_number),
      teacher_id: meta.teacher_id ? Number(meta.teacher_id) : null,
      // отправляем всю группу одним запросом: так быстрее (НФТ 2) и «всё или ничего» (П8)
      marks: students.map(s => ({ student_id: s.id, status: marks[s.id]?.status || 'present', reason: marks[s.id]?.reason || '' })),
    }
    try {
      const saved = await api('/attendance', { method: 'POST', body })
      localStorage.removeItem(draftKey(user))
      localStorage.setItem(LAST_DISCIPLINE, meta.discipline.trim())
      setResult(saved)
      setPhase('done')
      setRestored(false)
    } catch (e) {
      if (e instanceof NetworkError) {
        setPhase('offline') // черновик уже лежит в localStorage
      } else {
        setError(e.message)
        setPhase('edit')
      }
    }
  }

  function nextPair() {
    setMeta(freshMeta())
    setMarks(allPresent(students))
    setResult(null)
    setPhase('edit')
  }

  if (phase === 'done' && result) {
    return (
      <section className="card success">
        <h2>Сохранено ✓</h2>
        <p>{result.discipline}, {result.pair_number} пара: были <b>{result.present}</b> из {result.total}</p>
        <div className="row">
          <button className="primary" onClick={() => download(`/reports/attendance.xlsx?date_from=${result.date}&date_to=${result.date}`)}>
            Скачать отчёт за день (Excel)
          </button>
          <button onClick={nextPair}>Отметить следующую пару</button>
        </div>
      </section>
    )
  }

  return (
    <section>
      {phase === 'offline' && (
        <div className="banner warn">
          Нет связи. Отметка сохранена в черновике на этом устройстве и уйдёт сама, когда сеть вернётся.
          <button onClick={save}>Повторить сейчас</button>
        </div>
      )}
      {restored && phase === 'edit' && (
        <div className="banner info">
          Восстановлен неотправленный черновик.
          <button className="link" onClick={() => { localStorage.removeItem(draftKey(user)); nextPair(); setRestored(false) }}>Начать заново</button>
        </div>
      )}

      <div className="card">
        <div className="grid">
          <label className="wide">Дисциплина<input value={meta.discipline} onChange={field('discipline')} placeholder="Например, Базы данных" /></label>
          <label>Дата<input type="date" value={meta.date} max={isoDate()} onChange={field('date')} /></label>
          <label>Пара
            <select value={meta.pair_number} onChange={field('pair_number')}>
              {[1, 2, 3, 4, 5, 6, 7].map(n => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <label>Вид
            <select value={meta.kind} onChange={field('kind')}>
              <option>лекция</option><option>практика</option><option>лабораторная</option>
            </select>
          </label>
          <label>Преподаватель
            <select value={meta.teacher_id} onChange={field('teacher_id')}>
              <option value="">— не указан —</option>
              {teachers.map(t => <option key={t.id} value={t.id}>{t.full_name}</option>)}
            </select>
          </label>
        </div>
      </div>

      <div className="card">
        <div className="list-head">
          <b>Группа {user.group_name}</b>
          <span className="muted">+{counts.present} · н{counts.absent} · у{counts.excused}</span>
          <button className="link" onClick={() => setMarks(allPresent(students))}>Все были</button>
        </div>
        {students.map(s => {
          const m = marks[s.id] || { status: 'present' }
          return (
            <div key={s.id} className={`student ${m.status}`}>
              <div className="name">{s.full_name}</div>
              <div className="seg">
                {Object.entries(STATUS).map(([key, st]) => (
                  <button key={key} className={m.status === key ? `on ${key}` : ''} onClick={() => setStatus(s.id, key)}>{st.label}</button>
                ))}
              </div>
              {m.status === 'excused' && (
                <input className="reason" placeholder="Причина (справка, олимпиада…)" value={m.reason || ''} onChange={e => setReason(s.id, e.target.value)} />
              )}
            </div>
          )
        })}
      </div>

      {error && <div className="error">{error}</div>}
      <div className="sticky-actions">
        <button className="primary big" disabled={phase === 'saving' || !students.length} onClick={save}>
          {phase === 'saving' ? 'Сохраняем…' : `Сохранить отметку (${counts.present} из ${students.length})`}
        </button>
      </div>
    </section>
  )
}

function allPresent(students) {
  return Object.fromEntries(students.map(s => [s.id, { status: 'present', reason: '' }]))
}
