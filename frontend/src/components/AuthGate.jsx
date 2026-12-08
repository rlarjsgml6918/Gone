import React, { useEffect, useState } from 'react';
import { Lock, TrendingUp } from 'lucide-react';
import { AUTH_REQUIRED_EVENT, fetchAuthStatus, loginWithPassword } from '../api';

function Shell({ children }) {
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 sm:p-8">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-blue-500 text-white" aria-hidden="true"><TrendingUp size={20} strokeWidth={2.6} /></span>
          <span className="text-lg font-extrabold tracking-tight text-slate-900" translate="no">Geoni&apos;s Stock Vibe</span>
        </div>
        {children}
      </div>
    </main>
  );
}

function LoginForm({ onDone }) {
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    if (!pw || busy) return;
    setBusy(true);
    setError(null);
    try {
      await loginWithPassword(pw);
      setPw('');
      onDone();
    } catch (err) {
      setError(err.message);
      setPw('');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell>
      <h1 className="mt-6 flex items-center gap-2 text-xl font-extrabold text-slate-900"><Lock size={20} aria-hidden="true" /> 비밀번호를 입력해 주세요</h1>
      <p className="mt-1 text-sm text-slate-500">이 기기에서 처음 들어왔어요. 내 계좌 정보가 있어서 비밀번호가 필요해요.</p>
      <form onSubmit={submit} className="mt-5">
        <label htmlFor="gate-pw" className="sr-only">비밀번호</label>
        <input
          id="gate-pw"
          type="password"
          autoComplete="current-password"
          autoFocus
          value={pw}
          onChange={(e) => setPw(e.target.value)}
          maxLength={200}
          placeholder="비밀번호"
          className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-base text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
        />
        {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <button type="submit" disabled={busy || !pw} className="mt-4 w-full cursor-pointer rounded-xl bg-blue-600 px-4 py-3 text-base font-bold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300">
          {busy ? '확인 중…' : '들어가기'}
        </button>
      </form>
    </Shell>
  );
}

function Notice({ title, children }) {
  return (
    <Shell>
      <h1 className="mt-6 text-xl font-extrabold text-slate-900">{title}</h1>
      <div className="mt-2 space-y-2 text-sm leading-relaxed text-slate-600">{children}</div>
    </Shell>
  );
}

/** 앱 전체를 감싸서 로그인이 필요한 기기(폰 등)에서는 비밀번호를 먼저 받음. 이 PC에서 직접 쓸 때는 바로 통과.
 *  로그인 전에는 앱을 그리지 않으므로 계좌·시세 요청도 나가지 않음 */
export function AuthGate({ children }) {
  const [state, setState] = useState({ phase: 'loading' });

  useEffect(() => {
    let alive = true;
    fetchAuthStatus()
      .then((s) => alive && setState(!s.required || s.authenticated ? { phase: 'open' } : { phase: s.configured ? 'login' : 'nopw' }))
      .catch((e) => alive && setState(e.code === 'blocked_network' ? { phase: 'blocked' } : e.code === 'password_not_set' ? { phase: 'nopw' } : { phase: 'open' }));
    // 서버에 연결하지 못한 경우는 앱을 그대로 열어서(각 화면이 '서버를 확인해 주세요'를 알려 줌) 이 PC 개발 흐름을 해치지 않음
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    const onAuth = () => setState({ phase: 'login' });          // 사용 중에 로그인이 풀리면(30일 만료·비밀번호 변경) 다시 로그인 화면
    window.addEventListener(AUTH_REQUIRED_EVENT, onAuth);
    return () => window.removeEventListener(AUTH_REQUIRED_EVENT, onAuth);
  }, []);

  if (state.phase === 'open') return children;
  if (state.phase === 'login') return <LoginForm onDone={() => setState({ phase: 'open' })} />;
  if (state.phase === 'nopw') {
    return (
      <Notice title="아직 이 기기에서는 쓸 수 없어요">
        <p>다른 기기에서 쓰려면 먼저 이 앱이 켜져 있는 PC에서 비밀번호를 정해야 해요.</p>
        <p>PC에서 프로젝트 폴더의 <b>비밀번호 설정.bat</b>을 실행한 뒤, 서버를 다시 시작해 주세요.</p>
      </Notice>
    );
  }
  if (state.phase === 'blocked') {
    return (
      <Notice title="이 주소에서는 접속할 수 없어요">
        <p>Tailscale(암호화된 개인 통로) 안에서만 쓸 수 있어요. 일반 와이파이와 외부 인터넷에서는 막아 두었어요.</p>
      </Notice>
    );
  }
  return <Shell><p role="status" className="mt-6 text-sm text-slate-500">확인하는 중…</p></Shell>;
}
