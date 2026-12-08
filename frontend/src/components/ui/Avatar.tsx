import React from 'react';

export interface AvatarProps {
  src?: string;
  emoji?: string;
  name?: string;
  color?: string;
  size?: number;
  className?: string;
}

export const Avatar: React.FC<AvatarProps> = ({
  src,
  emoji,
  name = 'P',
  color = '#6366f1',
  size = 36,
  className = '',
}) => {
  const initial = (emoji || name.trim().charAt(0) || '◈').toUpperCase();
  return (
    <span
      style={{ width: size, height: size, backgroundColor: color }}
      className={`inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full font-semibold text-white select-none ${className}`}
      aria-label={name}
    >
      {src ? (
        <img src={src} alt={name} className="h-full w-full object-cover" />
      ) : (
        <span style={{ fontSize: Math.max(12, Math.round(size * 0.45)) }}>{initial}</span>
      )}
    </span>
  );
};
