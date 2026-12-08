import React, { useState } from 'react';
import { Check, Download, RotateCcw, ShieldCheck } from 'lucide-react';
import { deleteManualHolding, fetchAuthStatus, fetchKisBalance, fetchKisStatus, fetchManualHoldings, logout, resetSimAccount } from '../../api';
import { ALERT_PCTS, COLOR_MODES, FONT_SIZES, REFRESH_MODES, START_VIEWS, resetSettings, setSetting, useSettings } from '../../utils/settings';
import { setTheme, THEMES, useTheme } from '../../utils/theme';
import { useLivePoll } from '../../utils/useLivePoll';
import { clearAlerts, clearChat, clearEdu, clearRecent, clearWatchlist, setChatMine, useChatMine } from '../../utils/watchlist';
import { PageHeader } from './PageHeader';

// ───────────────────────────── 작은 부품 ─────────────────────────────

function Card({ id, title, desc, children }) {
  return (
    <section aria-labelledby={id} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-6">
      <h3 id={id} className="text-lg font-bold text-slate-900">{title}</h3>
      {desc && <p className="mt-1 text-sm text-slate-500">{desc}</p>}
      <div className="mt-4 space-y-5">{children}</div>
    </section>
  );
}

function Field({ label, desc, children }) {
  return (
    <div>
      <p className="text-sm font-bold text-slate-900">{label}</p>
      {desc && <p className="mt-0.5 text-xs text-slate-500">{desc}</p>}
      <div className="mt-2">{children}</div>
    </div>
  );
}

function Toggle({ checked, onChange, label, desc }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="min-w-0">
        <p className="text-sm font-bold text-slate-900">{label}</p>
        {desc && <p className="mt-0.5 text-xs text-slate-500">{desc}</p>}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={() => onChange(!checked)}
        className={`relative mt-0.5 h-6 w-11 shrink-0 cursor-pointer rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${checked ? 'bg-blue-600' : 'bg-slate-300'}`}
      >
        <span className={`absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${checked ? 'translate-x-5' : ''}`} aria-hidden="true" />
      </button>
    </div>
  );
}

function Segmented({ label, value, onChange, options }) {
  return (
    <div role="group" aria-label={label} className="inline-flex max-w-full gap-1 overflow-x-auto rounded-xl bg-slate-100 p-1 [scrollbar-width:none]">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={value === o.id}
          onClick={() => onChange(o.id)}
          className={`shrink-0 cursor-pointer whitespace-nowrap rounded-lg px-3.5 py-1.5 text-sm font-semibold transition-colors ${value === o.id ? 'bg-slate-300 text-slate-900' : 'text-slate-500 hover:text-slate-900'}`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** 카드형 선택지 (미리보기 + 이름 + 설명) */
function Choice({ on, onClick, label, desc, children }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={`cursor-pointer rounded-2xl border-2 p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${on ? 'border-blue-500 bg-blue-50' : 'border-slate-200 hover:border-slate-300'}`}
    >
      {children}
      <span className="mt-3 flex items-center gap-2">
        <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 ${on ? 'border-blue-500 bg-blue-500 text-white' : 'border-slate-300'}`} aria-hidden="true">
          {on && <Check size={12} strokeWidth={3.5} />}
        </span>
        <span className="font-bold text-slate-900">{label}</span>
        {on && <span className="text-xs font-semibold text-violet-400">사용 중</span>}
      </span>
      <span className="mt-1 block pl-7 text-sm text-slate-500">{desc}</span>
    </button>
  );
}

// 미리보기 그림은 지금 테마와 상관없이 항상 그 테마의 색으로 그림
const PREVIEW = {
  dark: { page: '#0a0d14', card: '#11151c', line: '#232a36', text: '#eef1f6', sub: '#8b95a7', up: '#ff6672', down: '#4a9bff', accent: '#7c5cf0' },
  light: { page: '#f2f4f6', card: '#ffffff', line: '#e5e8eb', text: '#191f28', sub: '#6b7684', up: '#e42939', down: '#2272eb', accent: '#7c5cf0' },
};

function ThemePreview({ id }) {
  const half = (c) => (
    <div className="flex-1 p-2.5" style={{ background: c.page }}>
      <div className="flex items-center gap-1.5">
        <span className="h-3.5 w-3.5 rounded-md" style={{ background: c.accent }} />
        <span className="h-1.5 w-10 rounded-full" style={{ background: c.text, opacity: 0.85 }} />
      </div>
      <div className="mt-2 rounded-md p-2" style={{ background: c.card, border: `1px solid ${c.line}` }}>
        <div className="h-1.5 w-8 rounded-full" style={{ background: c.sub }} />
        <div className="mt-1.5 flex items-end justify-between">
          <span className="h-2.5 w-12 rounded-full" style={{ background: c.text }} />
          <span className="flex gap-1">
            <span className="h-1.5 w-4 rounded-full" style={{ background: c.up }} />
            <span className="h-1.5 w-4 rounded-full" style={{ background: c.down }} />
          </span>
        </div>
      </div>
    </div>
  );
  return (
    <div aria-hidden="true" className="flex overflow-hidden rounded-xl" style={{ border: `1px solid ${PREVIEW.dark.line}` }}>
      {id === 'system' ? <>{half(PREVIEW.light)}{half(PREVIEW.dark)}</> : half(PREVIEW[id])}
    </div>
  );
}

const COLOR_SWATCH = {
  kr: { up: '#e42939', down: '#2272eb', upLabel: '+1.2%', downLabel: '-1.2%' },
  us: { up: '#059669', down: '#e42939', upLabel: '+1.2%', downLabel: '-1.2%' },
  cb: { up: '#d97706', down: '#2272eb', upLabel: '+1.2%', downLabel: '-1.2%' },
};

function ColorPreview({ id }) {
  const c = COLOR_SWATCH[id];
  return (
    <div aria-hidden="true" className="flex items-center justify-center gap-4 rounded-xl bg-slate-100 py-4 text-base font-extrabold tabular-nums">
      <span style={{ color: c.up }}>▲ {c.upLabel}</span>
      <span style={{ color: c.down }}>▼ {c.downLabel}</span>
    </div>
  );
}

/** 한 번 눌러 확인한 뒤에야 실행되는 지우기 버튼 */
function ConfirmAction({ label, confirmText, onConfirm }) {
  const [step, setStep] = useState('idle');     // idle | ask | busy | done | error
  const [msg, setMsg] = useState('');
  const run = async () => {
    setStep('busy');
    try { setMsg((await onConfirm()) || '지웠어요.'); setStep('done'); } catch (e) { setMsg(e.message || '실패했어요.'); setStep('error'); }
  };
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {step === 'ask' ? (
        <>
          <span className="text-slate-700">{confirmText}</span>
          <button type="button" onClick={run} className="cursor-pointer rounded-lg bg-red-600 px-3 py-1.5 font-semibold text-white hover:bg-red-500">지우기</button>
          <button type="button" onClick={() => setStep('idle')} className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-100">취소</button>
        </>
      ) : (
        <>
          <button type="button" disabled={step === 'busy'} onClick={() => { setMsg(''); setStep('ask'); }} className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50">{label}</button>
          {step === 'busy' && <span className="text-slate-500">지우는 중…</span>}
          {step === 'done' && <span role="status" className="text-emerald-700">{msg}</span>}
          {step === 'error' && <span role="alert" className="text-red-700">{msg}</span>}
        </>
      )}
    </div>
  );
}

// ───────────────────────────── 화면 ─────────────────────────────

function KisStatus() {
  const status = useLivePoll((signal) => fetchKisStatus(signal), 0, []);
  const [check, setCheck] = useState({ state: 'idle', text: '' });
  const cfg = status.data?.configured;

  const test = async () => {
    setCheck({ state: 'busy', text: '' });
    const parts = [];
    try {
      for (const env of ['real', 'paper']) {
        if (!cfg?.[env]) continue;
        const d = await fetchKisBalance(env);
        parts.push(`${env === 'real' ? '실전' : '모의'} 계좌 ${d.account} · 보유 ${d.positions.length}종목`);
      }
      setCheck({ state: 'ok', text: `${parts.join(' / ')} · ${new Date().toLocaleTimeString('ko-KR', { hourCycle: 'h23' })} 확인` });
    } catch (e) {
      setCheck({ state: 'error', text: e.message });
    }
  };

  const chip = (on) => `rounded-full px-2.5 py-1 text-xs font-bold ${on ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`;
  return (
    <>
      {status.error && <p role="alert" className="text-sm text-slate-600">서버에 연결하지 못했어요. 백엔드 서버가 켜져 있는지 확인해 주세요.</p>}
      {!status.error && !cfg && <div className="h-10 animate-pulse rounded-lg bg-slate-100" aria-hidden="true" />}
      {cfg && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <span className={chip(cfg.real)}>실전 키 {cfg.real ? '설정됨' : '없음'}</span>
            <span className={chip(cfg.paper)}>모의 키 {cfg.paper ? '설정됨' : '없음'}</span>
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-bold text-slate-600"><ShieldCheck size={13} aria-hidden="true" /> 조회 전용 (주문 기능 없음)</span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <button type="button" onClick={test} disabled={check.state === 'busy' || (!cfg.real && !cfg.paper)} className="cursor-pointer rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300">
              {check.state === 'busy' ? '확인 중…' : '연결 확인'}
            </button>
            {check.state === 'ok' && <span role="status" className="text-sm text-emerald-700">{check.text}</span>}
            {check.state === 'error' && <span role="alert" className="text-sm text-red-700">{check.text}</span>}
          </div>
          {!cfg.real && !cfg.paper && <p className="text-xs text-slate-500">프로젝트 폴더의 .env 파일에 KIS_ 항목을 채우고 서버를 다시 시작하면 연결돼요. 키는 화면이나 채팅에 붙여 넣지 마세요.</p>}
        </>
      )}
    </>
  );
}

function AccessSecurity() {
  const auth = useLivePoll((signal) => fetchAuthStatus(signal), 0, []);
  const [busy, setBusy] = useState(false);
  const a = auth.data;
  const out = async () => {
    setBusy(true);
    try { await logout(); } finally { window.location.reload(); }      // 로그인 화면으로 돌아감
  };
  return (
    <>
      {auth.error && <p role="alert" className="text-sm text-slate-600">서버에 연결하지 못했어요. 백엔드 서버가 켜져 있는지 확인해 주세요.</p>}
      {!auth.error && !a && <div className="h-10 animate-pulse rounded-lg bg-slate-100" aria-hidden="true" />}
      {a && (
        <>
          <ul className="space-y-1.5 text-sm text-slate-700">
            <li className="flex items-start gap-2"><ShieldCheck size={16} className="mt-0.5 shrink-0 text-emerald-600" aria-hidden="true" /> 폰 등 다른 기기는 Tailscale(암호화된 개인 통로) 안에서만, 비밀번호로 로그인해야 들어올 수 있어요. 집 와이파이는 '집 와이파이 모드'로 켰을 때만 허용돼요.</li>
            <li className="flex items-start gap-2"><ShieldCheck size={16} className="mt-0.5 shrink-0 text-emerald-600" aria-hidden="true" /> 비밀번호를 5번 틀리면 15분 동안 그 기기를 막아요.</li>
            <li className="flex items-start gap-2"><ShieldCheck size={16} className="mt-0.5 shrink-0 text-emerald-600" aria-hidden="true" /> 공용 와이파이나 외부 인터넷에서 오는 접속은 비밀번호가 맞아도 막아요.</li>
          </ul>
          <p className={`text-sm font-semibold ${a.configured ? 'text-emerald-700' : 'text-amber-800'}`}>
            {a.configured ? '다른 기기용 비밀번호가 설정돼 있어요.' : '다른 기기용 비밀번호가 아직 없어요. 지금은 이 PC에서만 쓸 수 있어요.'}
          </p>
          {a.required ? (
            <button type="button" disabled={busy} onClick={out} className="cursor-pointer rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50">
              {busy ? '로그아웃 중…' : '이 기기 로그아웃'}
            </button>
          ) : (
            <p className="text-xs text-slate-500">지금 이 PC에서 직접 쓰고 있어서 로그인이 필요 없어요. 비밀번호를 바꾸려면 프로젝트 폴더의 <b>비밀번호 설정.bat</b>을 다시 실행하세요(모든 기기가 로그아웃돼요).</p>
          )}
        </>
      )}
    </>
  );
}

async function exportBackup() {
  const local = {};
  for (let i = 0; i < localStorage.length; i += 1) {
    const k = localStorage.key(i);
    if (k?.startsWith('gsv.')) { try { local[k] = JSON.parse(localStorage.getItem(k)); } catch { local[k] = localStorage.getItem(k); } }
  }
  let manual = null;
  try { manual = (await fetchManualHoldings()).positions.map(({ ticker, name, market, qty, avg_price }) => ({ ticker, name, market, qty, avg_price })); } catch { /* 서버가 꺼져 있으면 브라우저 값만 내보냄 */ }
  const blob = new Blob([JSON.stringify({ exportedAt: new Date().toISOString(), browser: local, manualHoldings: manual }, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `geonis-stock-vibe-백업-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** 설정: 화면, 시세 갱신, 알림, AI 헬퍼, 한국투자증권 연결, 데이터 관리. 값은 이 브라우저에만 저장돼요 */
export function SettingsPage() {
  const s = useSettings();
  const theme = useTheme();
  const chatMine = useChatMine();
  const [exp, setExp] = useState('');

  return (
    <section aria-labelledby="set-title" className="space-y-4 sm:space-y-6">
      <PageHeader title={<span id="set-title">설정</span>} desc="이 브라우저에만 저장돼요. 폰과 PC는 각각 따로 정해요." />

      <Card id="set-screen" title="화면" desc="고르면 바로 바뀌어요.">
        <Field label="밝기">
          <div className="grid gap-3 sm:grid-cols-3">
            {THEMES.map((t) => (
              <Choice key={t.id} on={theme === t.id} onClick={() => setTheme(t.id)} label={t.label} desc={t.desc}><ThemePreview id={t.id} /></Choice>
            ))}
          </div>
        </Field>
        <Field label="상승·하락 색" desc="종목 가격, 차트, 손익 표시에 모두 적용돼요.">
          <div className="grid gap-3 sm:grid-cols-3">
            {COLOR_MODES.map((c) => (
              <Choice key={c.id} on={s.color === c.id} onClick={() => setSetting('color', c.id)} label={c.label} desc={c.desc}><ColorPreview id={c.id} /></Choice>
            ))}
          </div>
        </Field>
        <Field label="글자 크기" desc="화면 전체의 글자와 간격이 함께 커져요.">
          <Segmented label="글자 크기" value={s.font} onChange={(v) => setSetting('font', v)} options={FONT_SIZES} />
          <p className="mt-2 text-sm text-slate-700">예시: 삼성전자 78,400원 <span className="font-bold text-up-600">+1.20%</span></p>
        </Field>
        <Toggle
          checked={s.simple}
          onChange={(v) => setSetting('simple', v)}
          label="간편 화면"
          desc="글씨를 크게 하고, 메뉴와 어려운 정보(거래대금·시가총액, 차트 신호, 스타일 점검, AI 종합 분석 등)를 숨겨요."
        />
      </Card>

      <Card id="set-data-refresh" title="시세와 첫 화면">
        <Field label="시세 갱신 속도" desc="느리게 하면 데이터와 배터리를 아껴요. 시세 숫자가 가끔만 바뀌어도 괜찮을 때 좋아요.">
          <Segmented label="시세 갱신 속도" value={s.refresh} onChange={(v) => setSetting('refresh', v)} options={REFRESH_MODES} />
          <p className="mt-2 text-sm text-slate-600" role="status">{REFRESH_MODES.find((r) => r.id === s.refresh)?.desc}</p>
        </Field>
        <Field label="앱을 열면 처음 보는 화면">
          <Segmented label="처음 화면" value={s.startView} onChange={(v) => setSetting('startView', v)} options={START_VIEWS} />
        </Field>
      </Card>

      <Card id="set-alert" title="알림">
        <Toggle checked={s.alertsOn} onChange={(v) => setSetting('alertsOn', v)} label="가격 알림 확인" desc="앱이 열려 있는 동안 1분마다 목표가에 닿았는지 확인해요. 끄면 확인하지 않아요." />
        <Field label="목표가 채우기 기준" desc="알림 화면의 '현재가에서 N%' 버튼이 현재가에서 얼마나 떨어진 값으로 채울지 정해요.">
          <Segmented label="기본 변동폭" value={String(s.alertPct)} onChange={(v) => setSetting('alertPct', Number(v))} options={ALERT_PCTS.map((p) => ({ id: String(p), label: `${p}%` }))} />
        </Field>
      </Card>

      <Card id="set-ai" title="AI 주식 헬퍼">
        <Toggle checked={s.chatSave} onChange={(v) => setSetting('chatSave', v)} label="대화 저장" desc="끄면 헬퍼를 닫을 때 대화가 지워져요. 켜 두면 이 브라우저에 최근 20개가 남아요." />
        <Toggle checked={chatMine} onChange={setChatMine} label="내 모의투자·관심목록 참고하기 (기본값)" desc="켜면 내 보유 종목과 관심 종목 이름이 AI 서비스(Groq)로 전달돼요. 헬퍼 화면에서도 바꿀 수 있어요." />
        <ConfirmAction label="대화 지우기" confirmText="저장된 대화를 모두 지울까요?" onConfirm={async () => { clearChat(); return '대화를 지웠어요.'; }} />
      </Card>

      <Card id="set-security" title="접속 보안" desc="폰 등 다른 기기에서 이 앱에 들어올 때의 보호 설정이에요.">
        <AccessSecurity />
      </Card>

      <Card id="set-kis" title="한국투자증권 연결" desc="내 실계좌 화면에서 쓰는 연결 상태예요. 조회만 하고 주문은 할 수 없어요.">
        <KisStatus />
      </Card>

      <Card id="set-data" title="데이터 관리" desc="이 PC 안에만 저장된 정보예요. 지우면 되돌릴 수 없어요.">
        <div className="space-y-2">
          <button
            type="button"
            onClick={async () => { setExp(''); try { await exportBackup(); setExp('백업 파일을 내려받았어요.'); } catch { setExp('내보내지 못했어요.'); } }}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100"
          >
            <Download size={16} aria-hidden="true" /> 내 데이터 내보내기
          </button>
          {exp && <span role="status" className="ml-2 text-sm text-slate-600">{exp}</span>}
          <p className="text-xs text-slate-500">관심목록, 알림, 설정과 직접 입력한 보유 종목이 한 파일로 저장돼요. 내 보유 종목 정보가 들어 있으니 안전한 곳에만 보관하세요.</p>
        </div>
        <div className="space-y-3 border-t border-slate-200 pt-4">
          <ConfirmAction label="관심목록 지우기" confirmText="관심목록을 모두 지울까요?" onConfirm={async () => { clearWatchlist(); return '관심목록을 지웠어요.'; }} />
          <ConfirmAction label="알림 지우기" confirmText="만든 알림과 도달 기록을 모두 지울까요?" onConfirm={async () => { clearAlerts(); return '알림을 지웠어요.'; }} />
          <ConfirmAction label="최근 본 종목·교육 기록 지우기" confirmText="최근 본 종목과 읽은 교육 주제 기록을 지울까요?" onConfirm={async () => { clearRecent(); clearEdu(); return '기록을 지웠어요.'; }} />
          <ConfirmAction
            label="직접 입력한 보유 종목 지우기"
            confirmText="직접 입력한 보유 종목(토스증권 등)을 모두 지울까요?"
            onConfirm={async () => {
              const { positions } = await fetchManualHoldings();
              for (const p of positions) await deleteManualHolding(p.ticker);
              return `${positions.length}종목을 지웠어요.`;
            }}
          />
          <ConfirmAction label="시뮬레이터 계좌 초기화" confirmText="가상 계좌를 200만원으로 되돌릴까요? 거래 내역이 모두 지워져요." onConfirm={async () => { await resetSimAccount(); return '가상 계좌를 처음 상태로 되돌렸어요.'; }} />
        </div>
        <div className="border-t border-slate-200 pt-4">
          <ConfirmAction label="설정 초기화" confirmText="모든 설정을 처음 값(다크, 국내식 색 등)으로 되돌릴까요?" onConfirm={async () => { resetSettings(); setTheme('dark'); return '설정을 처음 값으로 되돌렸어요.'; }} />
          <p className="mt-2 inline-flex items-center gap-1 text-xs text-slate-500"><RotateCcw size={12} aria-hidden="true" /> 데이터는 그대로 두고 설정만 되돌려요.</p>
        </div>
      </Card>
    </section>
  );
}
