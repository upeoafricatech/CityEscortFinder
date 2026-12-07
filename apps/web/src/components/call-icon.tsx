export function CallIcon({ size = 20 }: { size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="none" aria-hidden="true">
      <path d="M8 3.3A9.4 9.4 0 0 0 3.9 17L2.8 21l4.1-1.1a9.4 9.4 0 0 0 13.5-4.1M15 3a7.2 7.2 0 0 1 6 6m-6-2.6A3.9 3.9 0 0 1 17.6 9"
        stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M8.9 6.2c-.5-.5-1-.5-1.6-.1-1.4 1-1.6 2.5-.8 4.2a13.4 13.4 0 0 0 6.3 6.4c1.7.8 3.3.5 4.4-.9.4-.6.4-1.2-.2-1.6l-2.4-1.5c-.6-.4-1-.1-1.5.4l-.6.6a8.1 8.1 0 0 1-3.2-3.3l.6-.6c.5-.5.6-.9.2-1.5L8.9 6.2Z"
        fill="currentColor" />
    </svg>
  );
}
