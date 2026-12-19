import type { CSSProperties } from "react";

/**
 * Meia quadra poliesportiva vista de cima, em tinta branca. As linhas se pintam
 * uma vez ao abrir a página (desligado para quem prefere menos movimento).
 */
export function Quadra({ className = "" }: { className?: string }) {
  const linha = "linha-pintada fill-none stroke-white";
  return (
    <svg viewBox="0 0 600 640" className={className} aria-hidden="true" focusable="false">
      <g strokeWidth="5" strokeLinecap="round" opacity="0.9">
        {/* contorno e linha do meio */}
        <rect x="20" y="20" width="560" height="600" className={linha} style={{ "--comprimento": 2320 } as CSSProperties} />
        {/* círculo central, cortado pela linha de fundo */}
        <path d="M 210 20 A 90 90 0 0 0 390 20" className={linha} style={{ "--comprimento": 290, animationDelay: "0.5s" } as CSSProperties} />
        {/* área do goleiro (futsal/handebol) */}
        <path d="M 120 620 L 120 520 Q 120 420 220 420 L 380 420 Q 480 420 480 520 L 480 620" className={linha} style={{ "--comprimento": 720, animationDelay: "0.3s" } as CSSProperties} />
        {/* garrafão e arco do basquete */}
        <path d="M 240 620 L 240 470 L 360 470 L 360 620" className={linha} style={{ "--comprimento": 420, animationDelay: "0.7s" } as CSSProperties} />
        <path d="M 60 620 L 60 560 A 240 240 0 0 1 540 560 L 540 620" className={linha} style={{ "--comprimento": 900, animationDelay: "0.9s" } as CSSProperties} />
      </g>
      {/* marca do pênalti, no laranja do cone */}
      <circle cx="300" cy="380" r="7" fill="#FF6A1F" />
    </svg>
  );
}
