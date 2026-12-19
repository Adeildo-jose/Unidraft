import { Link } from "react-router";

/** O nome em letra de placa, com o círculo central da quadra no lugar do pingo. */
export function Marca({ className = "" }: { className?: string }) {
  return (
    <Link to="/" className={`group inline-flex items-center gap-2 text-white ${className}`}>
      <svg viewBox="0 0 32 32" className="size-7" aria-hidden="true">
        <circle cx="16" cy="16" r="11" fill="none" stroke="currentColor" strokeWidth="2.5" />
        <path d="M16 2v28" stroke="currentColor" strokeWidth="2.5" />
        <circle cx="16" cy="16" r="3" fill="#FF6A1F" />
      </svg>
      <span className="font-placa text-2xl font-extrabold tracking-wide">Unidraft</span>
    </Link>
  );
}
