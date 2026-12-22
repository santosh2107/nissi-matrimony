import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useStaffAuth } from "../auth/useStaffAuth";
import { normalizeApiError } from "../services/api";
import logo from "../assets/logo.png";
import "./Login.css";

export function Login() {
  const { state, signIn } = useStaffAuth();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setSubmitting] = useState(false);

  if (state.status === "signedIn") {
    return <Navigate to={location.state?.from ?? "/"} replace />;
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await signIn(email, password);
    } catch (failure) {
      setError(normalizeApiError(failure).message);
      setSubmitting(false);
    }
  };

  return (
    <main className="login">
      <form className="login__card" onSubmit={handleSubmit}>
        <img className="login__logo" src={logo} alt="Nissi Matrimony" />
        <h1>Staff sign in</h1>
        <label className="login__field">
          Email
          <input
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label className="login__field">
          Password
          <input
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        {error && (
          <p className="login__error" role="alert">
            {error}
          </p>
        )}
        <button className="login__submit" type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
