import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { ROLE_NAMES } from '../utils.js'

// UC-6 «Назначить ролевые права доступа» + ответ на вопрос 4 из ПЗ7:
// группы и пользователей заводит учебный отдел
export default function Admin() {
  const [groups, setGroups] = useState([])
  const [users, setUsers] = useState([])
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')
  const [g, setG] = useState({ name: '', institute: '', course: 1 })
  const [u, setU] = useState({ full_name: '', login: '', password: '', role: 'student', group_id: '' })

  const load = () => Promise.all([api('/admin/groups'), api('/admin/users')])
    .then(([gs, us]) => { setGroups(gs); setUsers(us) })
    .catch(e => setError(e.message))
  useEffect(() => { load() }, [])

  // одна обёртка на все действия: показать ошибку или «готово», затем перечитать списки
  async function run(action, done) {
    setError(''); setOk('')
    try {
      await action()
      setOk(done)
      load()
      return true
    } catch (e) {
      setError(e.message) // например, П7: в группе уже есть староста
      return false // форму не чистим, чтобы не набирать всё заново
    }
  }

  const needsGroup = role => role === 'student' || role === 'starosta'

  return (
    <section>
      {error && <div className="error">{error}</div>}
      {ok && <div className="banner info">{ok}</div>}

      <div className="two-col">
        <form className="card" onSubmit={e => { e.preventDefault(); run(() => api('/admin/groups', { method: 'POST', body: { ...g, course: Number(g.course) } }), `Группа ${g.name} создана`).then(ok => ok && setG({ name: '', institute: '', course: 1 })) }}>
          <h3>Новая группа</h3>
          <label>Название<input value={g.name} onChange={e => setG({ ...g, name: e.target.value })} placeholder="ЭФБО-17-25" required /></label>
          <label>Институт<input value={g.institute} onChange={e => setG({ ...g, institute: e.target.value })} /></label>
          <label>Курс<input type="number" min={1} max={6} value={g.course} onChange={e => setG({ ...g, course: e.target.value })} /></label>
          <button className="primary">Создать</button>
        </form>

        <form className="card" onSubmit={e => { e.preventDefault(); run(() => api('/admin/users', { method: 'POST', body: { ...u, group_id: u.group_id ? Number(u.group_id) : null } }), `${u.full_name} добавлен(а)`).then(ok => ok && setU({ ...u, full_name: '', login: '', password: '' })) }}>
          <h3>Новый пользователь</h3>
          <label>ФИО<input value={u.full_name} onChange={e => setU({ ...u, full_name: e.target.value })} required /></label>
          <div className="grid">
            <label>Логин<input value={u.login} onChange={e => setU({ ...u, login: e.target.value })} required /></label>
            <label>Пароль<input value={u.password} onChange={e => setU({ ...u, password: e.target.value })} required minLength={4} /></label>
            <label>Роль<RoleSelect value={u.role} onChange={role => setU({ ...u, role })} /></label>
            <label>Группа<GroupSelect groups={groups} value={u.group_id} onChange={group_id => setU({ ...u, group_id })} disabled={!needsGroup(u.role)} /></label>
          </div>
          <button className="primary">Добавить</button>
        </form>
      </div>

      <div className="card">
        <h3>Пользователи и права</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>ФИО</th><th>Логин</th><th>Роль</th><th>Группа</th></tr></thead>
            <tbody>
              {users.map(x => (
                <tr key={x.id}>
                  <td>{x.full_name}</td>
                  <td className="muted">{x.login}</td>
                  <td>
                    {/* смена роли сразу уходит на сервер: права проверит «Пользователи и права» */}
                    <RoleSelect value={x.role} onChange={role => run(
                      () => api(`/admin/users/${x.id}`, { method: 'PATCH', body: { role, clear_group: !needsGroup(role) } }),
                      `${x.full_name}: теперь ${ROLE_NAMES[role].toLowerCase()}`)} />
                  </td>
                  <td>
                    <GroupSelect groups={groups} value={x.group_id ?? ''} disabled={!needsGroup(x.role)} onChange={gid => run(
                      () => api(`/admin/users/${x.id}`, { method: 'PATCH', body: gid ? { group_id: Number(gid) } : { clear_group: true } }),
                      `${x.full_name}: группа изменена`)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}

function RoleSelect({ value, onChange }) {
  return (
    <select value={value} onChange={e => onChange(e.target.value)}>
      {Object.entries(ROLE_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
    </select>
  )
}

function GroupSelect({ groups, value, onChange, disabled }) {
  return (
    <select value={value} onChange={e => onChange(e.target.value)} disabled={disabled}>
      <option value="">—</option>
      {groups.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}
    </select>
  )
}
