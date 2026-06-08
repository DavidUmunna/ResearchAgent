
import { FaGoogle } from "react-icons/fa";

interface ButtonProps {
  onClick: () => void
  children: React.ReactNode
}

export function Button({ onClick, children }: ButtonProps) {
  return (
    <button
      onClick={onClick}
      className="default-btn"
    >
      {children}
    </button>
  )
}

interface LoginButtonProps {
  children: React.ReactNode
}

export function LoginButton({ children }: LoginButtonProps) {
    return (
        <button type="submit"  className="login-btn">
            {children}
        </button>
    );
    
}
interface GoogleSignInButtonProps {
        onClick: (e: React.MouseEvent<HTMLButtonElement>) => void;
        children: React.ReactNode;
    }
export function GoogleSignInButton({ onClick, children }: GoogleSignInButtonProps) {
    return (
        <button onClick={onClick} className="google-btn">
             <FaGoogle />
             {children}
        </button>
    );
}

