import React, { useEffect, useState } from 'react';
import { fetchEducationTopics, fetchLesson } from '../../api';
import { markEduDone, useEduDone } from '../../utils/watchlist';
import { PageHeader } from './PageHeader';

function Quiz({ quiz }) {
  const [picked, setPicked] = useState({});
  return (
    <div className="space-y-4">
      {quiz.map((q, qi) => {
        const sel = picked[qi];
        return (
          <fieldset key={qi} className="rounded-xl border border-slate-200 bg-white p-4">
            <legend className="px-1 text-sm font-bold text-slate-900">Q{qi + 1}. {q.q}</legend>
            <div className="mt-2 space-y-1.5">
              {q.choices.map((c, ci) => {
                const answered = sel != null;
                const right = ci === q.answer;
                const cls = !answered
                  ? 'border-slate-200 hover:bg-slate-50'
                  : right ? 'border-emerald-300 bg-emerald-50' : ci === sel ? 'border-red-300 bg-red-50' : 'border-slate-200 opacity-70';
                return (
                  <button key={ci} type="button" disabled={answered} onClick={() => setPicked((p) => ({ ...p, [qi]: ci }))}
                          className={`flex w-full cursor-pointer items-start gap-2 rounded-lg border px-3 py-2 text-left text-sm disabled:cursor-default ${cls}`}>
                    <span className="font-semibold text-slate-500" aria-hidden="true">{ci + 1}.</span>
                    <span className="text-slate-800">{c}</span>
                    {answered && right && <span className="ml-auto font-bold text-emerald-700">정답</span>}
                    {answered && !right && ci === sel && <span className="ml-auto font-bold text-red-700">오답</span>}
                  </button>
                );
              })}
            </div>
            {sel != null && q.why && <p role="status" className="mt-2 text-sm text-slate-700">💡 {q.why}</p>}
          </fieldset>
        );
      })}
    </div>
  );
}

function Lesson({ id }) {
  const [state, setState] = useState({ id: null, data: null, error: null });

  useEffect(() => {
    const ctrl = new AbortController();
    fetchLesson(id, ctrl.signal)
      .then((data) => { setState({ id, data, error: null }); markEduDone(id); })
      .catch((e) => e.name !== 'AbortError' && setState({ id, data: null, error: e.message }));
    return () => ctrl.abort();
  }, [id]);

  if (state.id !== id) {
    return (
      <div role="status" aria-label="강의를 만드는 중" className="space-y-3">
        <p className="text-sm text-slate-600">AI가 강의를 만들고 있어요… 처음 한 번은 10초 정도 걸려요.</p>
        {[0, 1, 2].map((i) => <div key={i} className="h-24 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />)}
      </div>
    );
  }
  if (state.error) return <p role="alert" className="py-8 text-center text-sm text-slate-600">{state.error}</p>;
  const d = state.data;
  return (
    <article>
      <h3 className="text-xl font-extrabold text-slate-900">{d.title}</h3>
      <p className="mt-2 text-[15px] leading-relaxed text-slate-700">{d.intro}</p>
      <div className="mt-5 space-y-4">
        {d.sections.map((s, i) => (
          <section key={i} className="rounded-xl border border-slate-200 bg-white p-4">
            <h4 className="font-bold text-slate-900"><span className="mr-1.5 text-blue-600" aria-hidden="true">{i + 1}</span>{s.title}</h4>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-700">{s.body}</p>
            {s.example && <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700"><b className="text-slate-900">예시 </b>{s.example}</p>}
          </section>
        ))}
      </div>
      {d.mistakes?.length > 0 && (
        <section className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4">
          <h4 className="text-sm font-bold text-amber-900">초보가 자주 하는 실수</h4>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-amber-900">{d.mistakes.map((m, i) => <li key={i}>{m}</li>)}</ul>
        </section>
      )}
      {d.quiz?.length > 0 && (
        <section className="mt-5">
          <h4 className="mb-2 font-bold text-slate-900">퀴즈로 확인하기</h4>
          <Quiz key={id} quiz={d.quiz} />
        </section>
      )}
      {d.caution && <p className="mt-4 text-xs text-slate-500">⚠️ {d.caution}</p>}
      <p className="mt-2 text-[11px] text-slate-500">AI가 만든 일반 교육 자료예요. 제도·세율 등은 바뀔 수 있으니 중요한 내용은 공식 자료로 확인하세요. 특정 종목의 매수·매도를 권하는 내용이 아니에요.</p>
    </article>
  );
}

/** AI 주식교육: 주제를 고르면 AI가 초보자용 강의·예시·퀴즈를 만들어 줘요 (주제별로 저장돼 두 번째부터는 바로 열려요) */
export function EducationPage() {
  const [topics, setTopics] = useState({ data: null, error: null });
  const [current, setCurrent] = useState(null);
  const done = useEduDone();

  useEffect(() => {
    const ctrl = new AbortController();
    fetchEducationTopics(ctrl.signal)
      .then((data) => setTopics({ data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setTopics({ data: null, error: e.message }));
    return () => ctrl.abort();
  }, []);

  const groups = topics.data?.groups ?? [];
  const total = groups.reduce((n, g) => n + g.topics.length, 0);

  return (
    <section aria-labelledby="edu-title">
      <PageHeader title={<span id="edu-title">AI 주식교육</span>} desc="처음 시작하는 사람을 위한 짧은 강의예요. 주제를 고르면 AI가 설명과 예시, 퀴즈를 만들어요.">
        {total > 0 && <p className="text-sm text-slate-600 tabular-nums">읽은 주제 <b className="text-slate-900">{done.filter((d) => groups.some((g) => g.topics.some((t) => t.id === d))).length}</b> / {total}</p>}
      </PageHeader>
      {topics.error && <p role="alert" className="py-10 text-center text-sm text-slate-600">{topics.error}</p>}

      <div className="grid gap-5 lg:grid-cols-[18rem_minmax(0,1fr)] lg:items-start">
        <nav aria-label="교육 주제" className="space-y-4 lg:sticky lg:top-32 lg:max-h-[calc(100vh-9rem)] lg:overflow-y-auto">
          {groups.map((g) => (
            <div key={g.id}>
              <h3 className="mb-1 px-1 text-xs font-bold uppercase tracking-wide text-slate-500">{g.title}</h3>
              <ul className="space-y-1">
                {g.topics.map((t) => (
                  <li key={t.id}>
                    <button type="button" onClick={() => setCurrent(t.id)} aria-current={current === t.id ? 'true' : undefined}
                            className={`flex w-full cursor-pointer items-start gap-2 rounded-lg border px-3 py-2 text-left ${current === t.id ? 'border-blue-300 bg-blue-50' : 'border-slate-200 bg-white hover:bg-slate-50'}`}>
                      <span className={`mt-0.5 text-xs ${done.includes(t.id) ? 'text-emerald-600' : 'text-slate-300'}`} aria-hidden="true">●</span>
                      <span className="min-w-0">
                        <span className="block text-sm font-semibold text-slate-900">{t.title}</span>
                        <span className="block text-xs text-slate-500">{t.summary}</span>
                        {done.includes(t.id) && <span className="sr-only">읽음</span>}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="min-w-0" aria-live="polite">
          {current ? <Lesson key={current} id={current} /> : (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
              <p className="font-semibold text-slate-800">왼쪽에서 궁금한 주제를 골라 보세요</p>
              <p className="mt-1 text-sm text-slate-600">처음이라면 &lsquo;기초&rsquo;의 첫 주제부터 읽어 보는 걸 추천해요.</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
