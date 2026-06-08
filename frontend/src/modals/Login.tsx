import { useState } from "react";
import { LoginButton } from "../components/button";
import { GoogleLogin } from "@react-oauth/google";
import {useAuth } from "../contexts/AuthContext";
import { Success } from "./success";
interface LoginProps {
  onClose: () => void
}
export default function Login({ onClose }: LoginProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showSuccess, setShowSuccess] = useState(false)
  const { login, loginWithGoogle } = useAuth()

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    try{
      const ok = await login(email, password)
      if (ok) {
        setShowSuccess(true)
      } else {
        alert('Invalid email or password.')
      }
    }catch(err){
      alert('Login failed: ' + err)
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
        <h2 >Login</h2>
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
            <LoginButton>Login</LoginButton>
            <div style={{ display: 'flex', justifyContent: 'center', marginTop: '8px' }}>
              <GoogleLogin
                onSuccess={async (cr) => {
                  if (!cr.credential) { alert('Google Sign-In failed.'); return; }
                  const ok = await loginWithGoogle(cr.credential);
                  if (ok) onClose();
                  else alert('Google Sign-In failed.');
                }}
                onError={() => alert('Google Sign-In failed.')}
                useOneTap={false}
              />
            </div>
          </form>
        </div>
      </div>
      {showSuccess && <Success onClose={() => setShowSuccess(false)} />}
    </div>
  )
}