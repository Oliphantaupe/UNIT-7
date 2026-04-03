import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Posts from './pages/Posts'
import Observations from './pages/Observations'
import Entities from './pages/Entities'
import PersonalityPage from './pages/Personality'
import UserProfiles from './pages/UserProfiles'
import Comments from './pages/Comments'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="posts" element={<Posts />} />
        <Route path="observations" element={<Observations />} />
        <Route path="entities" element={<Entities />} />
        <Route path="personality" element={<PersonalityPage />} />
        <Route path="profiles" element={<UserProfiles />} />
        <Route path="comments" element={<Comments />} />
      </Route>
    </Routes>
  )
}
