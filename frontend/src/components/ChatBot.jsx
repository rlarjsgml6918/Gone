import React, { useEffect, useRef, useState } from 'react';
import { MessageCircle } from 'lucide-react';
import { sendChat } from '../api';
import { clearChat, getChat, setChat, setChatMine, useChat, useChatMine, useWatchlist } from '../utils/watchlist';

const MAX_CHARS = 500;
const SUGGESTIONS = [
  '삼성전자는 어떤 회사야?',
  '엔비디아를 버핏 스타일로 보면 어때?',
  'PER이 뭐야? 쉽게 알려줘',
  '내 모의투자 보유 종목 요약해줘',
];

/** **굵게** 만 지원하는 아주 작은 글 렌더러 (HTML을 직접 넣지 않아서 안전함) */
function RichText({ text }) {
  return text.split('\n').map((line, i) => (
    <p key={i} className={line.trim() ? '' : 'h-2'}>
      {line.split(/(\*\*[^*]+\*\*)/g).map((part, j) => (
        part.startsWith('**') && part.endsWith('**') && part.length > 4
          ? <b key={j}>{part.slice(2, -2)}</b>
          : <React.Fragment key={j}>{part}</React.Fragment>
      ))}
    </p>
  ));
}

function Bubble({ m, onSelectStock }) {
  const mine = m.role === 'user';
  return (
    <li className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
      <div className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${mine ? 'bg-blue-600 text-white' : 'border border-slate-200 bg-white text-slate-800'}`}>
        <div className="break-words [overflow-wrap:anywhere]"><RichText text={m.content} /></div>
        {!mine && m.ai === false && (
          <p className="mt-1.5 border-t border-slate-100 pt-1 text-[11px] text-slate-500">AI 없이 이 앱이 확인한 정보만 정리한 답이에요.</p>
        )}
        {!mine && m.stocks?.length > 0 && (
          <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="언급된 종목">
            {m.stocks.map((s) => (
              <li key={s.ticker}>
                <button type="button" onClick={() => onSelectStock({ ticker: s.ticker, name: s.name })}
                        className="cursor-pointer rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-violet-300 hover:bg-blue-100">
                  {s.name} 상세 보기 →
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </li>
  );
}

/** AI 주식 헬퍼 챗봇 패널. 종목 이름을 넣어 물으면 그 종목의 실제 자료(지표·투자 스타일 점검·뉴스)를 근거로 답해요 */
export function ChatBot({ open, onClose, onSelectStock }) {
  const messages = useChat();
  const useMine = useChatMine();
  const watch = useWatchlist();
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const inputRef = useRef(null);
  const endRef = useRef(null);
  const ctrlRef = useRef(null);

  // 열리면 입력칸으로 포커스, Esc로 닫기
  useEffect(() => {
    if (!open) return undefined;
    inputRef.current?.focus();
    const onKey = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  useEffect(() => () => ctrlRef.current?.abort(), []);

  // 폰: 열려 있는 동안 뒤 화면이 같이 스크롤되지 않게 잠그고, 키보드가 올라오면 보이는 영역(visualViewport)에 맞춰 채팅창 크기를 줄임
  const boxRef = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const vv = window.visualViewport;
    const fit = () => {
      const el = boxRef.current;
      if (!el || !vv) return;
      el.style.top = `${vv.offsetTop}px`;
      el.style.height = `${vv.height}px`;
      window.scrollTo(0, 0);
    };
    fit();
    vv?.addEventListener('resize', fit);
    vv?.addEventListener('scroll', fit);
    return () => {
      document.body.style.overflow = prevOverflow;
      vv?.removeEventListener('resize', fit);
      vv?.removeEventListener('scroll', fit);
    };
  }, [open]);

  // 새 글이 생기면 맨 아래로
  useEffect(() => { endRef.current?.scrollIntoView({ block: 'end' }); }, [messages.length, busy, open]);

  if (!open) return null;

  const send = async (text) => {
    const q = (text ?? draft).trim().slice(0, MAX_CHARS);
    if (!q || busy) return;
    const history = getChat().map(({ role, content }) => ({ role, content }));
    setChat([...getChat(), { role: 'user', content: q }]);
    setDraft('');
    setError(null);
    setBusy(true);
    ctrlRef.current?.abort();
    ctrlRef.current = new AbortController();
    try {
      const r = await sendChat({ message: q, history, useMyData: useMine, watchlist: useMine ? watch.map((w) => w.name) : [] }, ctrlRef.current.signal);
      setChat([...getChat(), { role: 'assistant', content: r.reply, stocks: r.stocks, ai: r.ai }]);
    } catch (e) {
      if (e.name !== 'AbortError') setError(e.message || '답을 받지 못했어요. 서버가 켜져 있는지 확인해 주세요.');
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  };

  return (
    <div ref={boxRef} className="fixed inset-x-0 top-0 z-[80] h-dvh overscroll-contain">
      <div className="absolute inset-0 bg-black/30 sm:bg-transparent" onClick={onClose} aria-hidden="true" />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="chat-title"
        className="absolute inset-x-0 bottom-0 top-10 flex flex-col rounded-t-2xl border border-slate-200 bg-slate-50 shadow-2xl sm:inset-y-4 sm:left-auto sm:right-4 sm:w-[26rem] sm:rounded-2xl"
      >
        <header className="flex items-center gap-2 border-b border-slate-200 bg-white px-4 py-3 sm:rounded-t-2xl">
          <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-violet-400"><MessageCircle size={20} /></span>
          <div className="min-w-0 flex-1">
            <h2 id="chat-title" className="text-base font-bold text-slate-900">AI 주식 헬퍼</h2>
            <p className="text-[11px] text-slate-500">종목 이름을 넣어 물어보세요. 앱이 확인한 자료로 답해요.</p>
          </div>
          {messages.length > 0 && (
            <button type="button" onClick={() => { clearChat(); setError(null); }} className="cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-100 hover:text-red-600">대화 지우기</button>
          )}
          <button type="button" onClick={onClose} aria-label="AI 헬퍼 닫기" className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-full text-xl leading-none text-slate-500 hover:bg-slate-100">×</button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-3 py-3" aria-live="polite">
          {messages.length === 0 ? (
            <div>
              <p className="rounded-xl border border-slate-200 bg-white p-3 text-sm leading-relaxed text-slate-700">
                안녕하세요! 주식이 처음이어도 괜찮아요. 종목이 어떤 회사인지, 숫자(PER·ROE 등)가 무슨 뜻인지, 투자 스타일로 보면 어떤지 물어보세요.
                <span className="mt-1.5 block text-xs text-slate-500">오를지 내릴지 맞히거나 사라·팔라고 권하지는 않아요. 투자 판단과 책임은 본인에게 있어요.</span>
              </p>
              <p className="mb-1.5 mt-3 text-xs font-bold text-slate-500">이렇게 물어볼 수 있어요</p>
              <ul className="flex flex-col gap-1.5">
                {SUGGESTIONS.map((s) => (
                  <li key={s}>
                    <button type="button" onClick={() => send(s)} disabled={busy}
                            className="w-full cursor-pointer rounded-xl border border-slate-200 bg-white px-3 py-2 text-left text-sm text-slate-800 hover:border-blue-300 hover:bg-blue-50 disabled:opacity-50">{s}</button>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <ul className="space-y-2.5">
              {messages.map((m, i) => <Bubble key={i} m={m} onSelectStock={onSelectStock} />)}
              {busy && (
                <li className="flex justify-start" role="status">
                  <div className="rounded-2xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-500">
                    <span className="motion-safe:animate-pulse">자료를 모으고 답을 쓰는 중…</span>
                  </div>
                </li>
              )}
            </ul>
          )}
          {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div ref={endRef} />
        </div>

        <footer className="border-t border-slate-200 bg-white p-3 sm:rounded-b-2xl">
          <label className="flex cursor-pointer items-start gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={useMine} onChange={(e) => setChatMine(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-blue-600" />
            <span>
              <b className="text-slate-800">내 모의투자 보유·관심목록 참고하기</b>
              {useMine && <span className="block text-amber-800">켜져 있어요: 내 보유 종목과 관심 종목 이름이 AI 서비스(Groq)로 전달돼요.</span>}
            </span>
          </label>
          <form onSubmit={(e) => { e.preventDefault(); send(); }} className="mt-2 flex items-end gap-2">
            <label htmlFor="chat-input" className="sr-only">AI 헬퍼에게 질문하기</label>
            <textarea
              id="chat-input"
              ref={inputRef}
              rows={2}
              maxLength={MAX_CHARS}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }}
              placeholder="예: 삼성전자 지금 어때?"
              className="min-h-[2.75rem] flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
            />
            <button type="submit" disabled={busy || !draft.trim()}
                    className="h-11 shrink-0 cursor-pointer rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300">보내기</button>
          </form>
          <p className="mt-1 text-right text-[11px] tabular-nums text-slate-400">{draft.length}/{MAX_CHARS} · Enter로 보내기, Shift+Enter로 줄바꿈</p>
        </footer>
      </section>
    </div>
  );
}
