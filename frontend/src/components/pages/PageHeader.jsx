import React from 'react';

export function PageHeader({ title, desc, children }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
      <div className="min-w-0">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h2>
        {desc && <p className="mt-1 hidden text-sm text-slate-600 sm:block">{desc}</p>}
      </div>
      {children}
    </div>
  );
}

export function EmptyState({ title, children }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
      <p className="font-semibold text-slate-800">{title}</p>
      {children && <p className="mt-1 text-sm text-slate-600">{children}</p>}
    </div>
  );
}
