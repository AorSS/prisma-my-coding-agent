import React from 'react';

export interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon = '◈',
  title,
  description,
  action,
}) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 px-6 py-8 text-center">
    <div className="mb-2 text-2xl text-indigo-400" aria-hidden="true">
      {icon}
    </div>
    <p className="text-sm font-medium text-slate-200">{title}</p>
    {description && <p className="mt-1 max-w-sm text-xs text-slate-400">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);
