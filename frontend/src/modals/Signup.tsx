import {useState} from "react";
import { LoginButton } from "../components/button";
import { useAuth } from "../contexts/AuthContext";

interface SignupProps {
  onClose: () => void
}

export default function Signup({ onClose }: SignupProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const { signUp } = useAuth()

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    const result = await signUp({ email, password, firstName: '', lastName: '' })
    if (result.success) {
      onClose()
    } else {
      setError(result.error ?? 'Sign up failed. Please try again.')
    }
  }

  return (
    <div
      className="login-modal-bg"
      onClick={onClose}
      
    >
      <div
        className="login-modal"
        onClick={e => e.stopPropagation()}
       
       >
        <h2 >Sign Up</h2>
        <div >
          <form onSubmit={handleSubmit} className="login-form">
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              className="login-fields"
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              className="login-fields"
            />
            {error && <p style={{ color: 'red', fontSize: '0.85rem' }}>{error}</p>}
            <LoginButton>Sign Up</LoginButton>
          </form>
        </div>
      </div>
    </div>
  )
}