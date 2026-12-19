import { useEffect, useState } from 'react'
import { api, auth } from './api.js'
import { ROLE_NAMES } from './utils.js'
import Login from './screens/Login.jsx'
import MarkAttendance from './screens/MarkAttendance.jsx'
import Deadlines from './screens/Deadlines.jsx'
import Qna from './screens/Qna.jsx'
import Journal from './screens/Journal.jsx'
import Admin from './screens/Admin.jsx'

// Один сайт на всех, но каждый видит своё по роли (ПЗ5, описание контейнера «Сайт»)
const TABS = {
  starosta: [['mark', 'Отметка'], ['deadlines', 'Дедлайны'], ['qna', 'QnA'], ['journal', 'Журнал']],
  student: [['deadlines', 'Дедлайны'], ['qna', 'QnA']],
  teacher: [['journal', 'Отметки и отчёты']],
  admin: [['admin', 'Группы и права'], ['journal', 'Журнал']],
}

export default function App() {
  const [user, setUser] = useState(null)
  const [booting, setBooting] = useState(Boolean(auth.token))
  const [tab, setTab] = useState(null)
  const [editLesson, setEditLesson] = useState(null) // занятие из журнала, которое староста хочет исправить

  useEffect(() => {
    // токен остался с прошлого раза? спросим сервер, кто мы
    if (auth.token) api('/me').then(enter).catch(() => {}).finally(() => setBooting(false))
    const onLogout = () => setUser(null)
    window.addEventListener('sh:logout', onLogout)
    return () => window.removeEventListener('sh:logout', onLogout)
  }, [])

  function enter(u) {
    setUser(u)
    setTab(TABS[u.role][0][0])
  }

  function logout() {
    auth.token = null
    setUser(null)
  }

  if (booting) return <div className="center muted">Загрузка…</div>
  if (!user) return <Login onLogin={enter} />

  const openForEdit = lesson => { setEditLesson(lesson); setTab('mark') }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">Староста<span>Хелпер</span></div>
        <div className="who">
          <div>{user.full_name}</div>
          <small>{ROLE_NAMES[user.role]}{user.group_name ? ` · ${user.group_name}` : ''}</small>
        </div>
        <button className="ghost" onClick={logout}>Выйти</button>
      </header>

      <nav className="tabs">
        {TABS[user.role].map(([key, title]) => (
          <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{title}</button>
        ))}
      </nav>

      <main>
        {tab === 'mark' && <MarkAttendance user={user} editLesson={editLesson} onEdited={() => setEditLesson(null)} />}
        {tab === 'deadlines' && <Deadlines canEdit={user.role === 'starosta'} />}
        {tab === 'qna' && <Qna canEdit={user.role === 'starosta'} />}
        {tab === 'journal' && <Journal user={user} onEdit={user.role === 'starosta' ? openForEdit : null} />}
        {tab === 'admin' && <Admin />}
      </main>
    </div>
  )
}
