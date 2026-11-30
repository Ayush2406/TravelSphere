import React, { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { useAuth } from '../context/AuthContext';
import { formatError } from '../utils/formatError';
import './LoginPage.css';

/**
 * LoginPage - Sign in to Travel Sphere.
 * Matches the clean aesthetic of the primary visual reference.
 */
export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const shouldReduceMotion = useReducedMotion();

  const [form, setForm] = useState({ username: '', password: '' });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (e) =>
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.username.trim() || !form.password) {
      setError('Please enter both your username and password.');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      await login(form);
      const returnTo = location.state?.from;
      const destination = typeof returnTo === 'string' && returnTo.startsWith('/') && returnTo !== '/login'
        ? returnTo
        : '/feed';
      navigate(destination, { replace: true });
    } catch (err) {
      setError(formatError(err, 'Login failed. Please check your credentials.'));
    } finally {
      setSubmitting(false);
    }
  };

  const enter = (delay = 0) => ({
    initial: shouldReduceMotion ? false : { opacity: 0, y: 18 },
    animate: { opacity: 1, y: 0 },
    transition: {
      duration: shouldReduceMotion ? 0 : 0.62,
      delay: shouldReduceMotion ? 0 : delay,
      ease: [0.2, 0.75, 0.25, 1],
    },
  });

  return (
    <div className="travel-login-page">
      <div className="travel-login-shell">
        <motion.header className="travel-login-header" {...enter(0)}>
          <Link to="/" className="travel-login-brand" aria-label="Travel Sphere home">
            <img className="travel-login-brand-mark" src="/assets/travel-sphere-mark-ivory.svg" alt="" />
            <span>TRAVEL SPHERE</span>
          </Link>
          <span className="travel-login-header-note">PLAN · PROTECT · SAVE · DISCOVER</span>
        </motion.header>

        <main className="travel-login-main">
          <section className="travel-login-intro" aria-labelledby="travel-login-title">
            <motion.div className="travel-login-copy" {...enter(0.08)}>
              <p className="travel-login-eyebrow"><span aria-hidden="true" /> A COMMUNITY FOR THE CURIOUS</p>
              <h1 id="travel-login-title">Your next journey <em>begins here.</em></h1>
              <p className="travel-login-description">
                Discover destinations worth remembering and connect with travelers who make every place feel closer.
              </p>
            </motion.div>

            <motion.div
              className="travel-login-orbit"
              role="img"
              aria-label="Travel Sphere orbital illustration"
              {...enter(0.2)}
            >
              <motion.div
                className="travel-login-ring travel-login-ring--outer"
                aria-hidden="true"
                animate={shouldReduceMotion ? { rotate: 0 } : { rotate: 360 }}
                transition={shouldReduceMotion ? { duration: 0 } : { duration: 78, repeat: Infinity, ease: 'linear' }}
              >
                <motion.span
                  className="travel-login-marker travel-login-marker--gold"
                  animate={shouldReduceMotion ? { scale: 1 } : { scale: [1, 1.14, 1], opacity: [0.72, 1, 0.72] }}
                  transition={shouldReduceMotion ? { duration: 0 } : { duration: 4.8, repeat: Infinity, ease: 'easeInOut' }}
                />
              </motion.div>
              <motion.div
                className="travel-login-ring travel-login-ring--middle"
                aria-hidden="true"
                animate={shouldReduceMotion ? { rotate: 0 } : { rotate: -360 }}
                transition={shouldReduceMotion ? { duration: 0 } : { duration: 64, repeat: Infinity, ease: 'linear' }}
              >
                <motion.span
                  className="travel-login-marker travel-login-marker--sage"
                  animate={shouldReduceMotion ? { scale: 1 } : { scale: [1, 1.18, 1] }}
                  transition={shouldReduceMotion ? { duration: 0 } : { duration: 5.4, repeat: Infinity, ease: 'easeInOut', delay: 0.7 }}
                />
              </motion.div>
              <motion.div
                className="travel-login-ring travel-login-ring--inner"
                aria-hidden="true"
                animate={shouldReduceMotion ? { rotate: 0 } : { rotate: 360 }}
                transition={shouldReduceMotion ? { duration: 0 } : { duration: 54, repeat: Infinity, ease: 'linear' }}
              >
                <span className="travel-login-marker travel-login-marker--small" />
              </motion.div>
              <motion.div
                className="travel-login-orbit-core"
                aria-hidden="true"
                animate={shouldReduceMotion ? { scale: 1 } : { scale: [1, 1.035, 1] }}
                transition={shouldReduceMotion ? { duration: 0 } : { duration: 5.2, repeat: Infinity, ease: 'easeInOut' }}
              >
                <span>TS</span>
              </motion.div>
              <span className="travel-login-orbit-caption travel-login-orbit-caption--top" aria-hidden="true">GO FURTHER</span>
              <span className="travel-login-orbit-caption travel-login-orbit-caption--bottom" aria-hidden="true">TOGETHER</span>
            </motion.div>
          </section>

          <motion.section className="travel-login-form-section" aria-labelledby="travel-login-form-title" {...enter(0.16)}>
            <div className="travel-login-form-heading">
              <p className="travel-login-form-eyebrow">WELCOME BACK, EXPLORER</p>
              <h2 id="travel-login-form-title">Sign in to your world.</h2>
              <p>Continue discovering places, sharing stories and connecting with travelers.</p>
            </div>

            {error && (
              <div className="travel-login-error" id="login-error" role="alert">
                <span className="travel-login-error-mark" aria-hidden="true">!</span>
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="travel-login-form" noValidate>
              <motion.div className="travel-login-field" {...enter(0.26)}>
                <label htmlFor="username">Username</label>
                <input
                  id="username"
                  name="username"
                  type="text"
                  placeholder="Your username"
                  value={form.username}
                  onChange={handleChange}
                  autoComplete="username"
                  aria-describedby={error ? 'login-error' : undefined}
                  required
                />
              </motion.div>

              <motion.div className="travel-login-field" {...enter(0.34)}>
                <label htmlFor="password">Password</label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  placeholder="Enter your password"
                  value={form.password}
                  onChange={handleChange}
                  autoComplete="current-password"
                  aria-describedby={error ? 'login-error' : undefined}
                  required
                />
              </motion.div>

              <motion.button
                type="submit"
                className="travel-login-submit"
                disabled={submitting}
                {...enter(0.42)}
                whileHover={shouldReduceMotion || submitting ? undefined : { y: -2 }}
                whileTap={shouldReduceMotion || submitting ? undefined : { scale: 0.99 }}
              >
                {submitting ? (
                  <>
                    <span className="travel-login-spinner" aria-hidden="true" />
                    <span>Signing in…</span>
                  </>
                ) : (
                  <>
                    <span>SIGN IN</span>
                    <span className="travel-login-submit-arrow" aria-hidden="true">↗</span>
                  </>
                )}
              </motion.button>
            </form>

            <p className="travel-login-register">
              New to Travel Sphere?{' '}
              <Link to="/register">Create an account</Link>
            </p>
          </motion.section>
        </main>

        <footer className="travel-login-footer" aria-hidden="true">
          <span>DISCOVER DESTINATIONS</span><i />
          <span>SHARE YOUR JOURNEY</span><i />
          <span>FIND YOUR PEOPLE</span>
        </footer>
      </div>
    </div>
  );
}
