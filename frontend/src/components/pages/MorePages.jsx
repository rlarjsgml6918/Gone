import React from 'react';
import { CongressTradesWidget } from '../CongressTradesWidget';
import { PageHeader } from './PageHeader';

/** 더보기 ▸ 미국 의원 · 유명 투자자 거래 */
export function InsidersPage({ onSelectStock }) {
  return (
    <section aria-labelledby="ins-title">
      <PageHeader title={<span id="ins-title">미국 의원 · 유명 투자자 거래</span>} desc="공시로 확인되는 거래예요. 공시는 실제 거래보다 늦게 나와요." />
      <CongressTradesWidget onSelectStock={onSelectStock} />
    </section>
  );
}

const SOURCES = [
  ['종목 시세·뉴스', '네이버 금융, Yahoo Finance, Google 뉴스'],
  ['AI 분석·교육', 'Groq 무료 AI 모델 (뉴스 제목과 계산된 숫자를 바탕으로 설명만 해요)'],
  ['유명 투자자', '미국 SEC 13F 공시 (분기 말 기준, 45일 뒤에 공개)'],
  ['미국 의원 거래', '미국 하원 사무처의 공개 거래 신고서(PTR)'],
  ['휴장일', 'holidays 라이브러리와 NYSE 조기 폐장일 목록'],
];

/** 더보기 ▸ 이용 안내 · 유의사항 */
export function AboutPage() {
  return (
    <section aria-labelledby="about-title" className="max-w-3xl">
      <PageHeader title={<span id="about-title">이용 안내 · 유의사항</span>} />
      <div role="note" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900">
        <p className="font-bold">⚠️ 꼭 읽어 주세요</p>
        <ul className="mt-1.5 list-disc space-y-1 pl-5">
          <li>이 앱의 추천과 분석은 AI와 과거 데이터로 만든 <b>참고 자료</b>예요. 오를 거라고 확신하지 마세요.</li>
          <li>뉴스는 이미 주가에 반영됐을 수 있고, AI가 기사를 잘못 해석할 수도 있어요.</li>
          <li>&lsquo;종합 분석 긍정&rsquo;은 과거 성적과 지금 뉴스에 나쁜 신호가 없다는 뜻이지, 앞으로 오른다는 뜻이 아니에요.</li>
          <li>투자 판단과 책임은 본인에게 있어요. 이 앱은 투자 자문이 아니에요.</li>
        </ul>
      </div>
      <h3 className="mb-2 mt-6 font-bold text-slate-900">데이터 출처</h3>
      <dl className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white text-sm">
        {SOURCES.map(([k, v]) => (
          <div key={k} className="flex flex-wrap gap-x-4 gap-y-0.5 px-4 py-2.5">
            <dt className="w-28 shrink-0 font-semibold text-slate-900">{k}</dt>
            <dd className="min-w-0 text-slate-700">{v}</dd>
          </div>
        ))}
      </dl>
      <h3 className="mb-2 mt-6 font-bold text-slate-900">내 정보는 어디에 저장되나요?</h3>
      <p className="text-sm leading-relaxed text-slate-700">관심목록, 알림, 교육 진행 상황은 서버가 아니라 <b>이 브라우저</b>에만 저장돼요. 다른 기기나 다른 브라우저에서는 보이지 않고, 브라우저 데이터를 지우면 사라져요.</p>
    </section>
  );
}
