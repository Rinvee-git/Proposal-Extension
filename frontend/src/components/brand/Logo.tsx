import { useId, useState } from "react";
import { BookOpenText } from "lucide-react";
import { cn } from "../../lib/utils";
import { brand } from "./brand.config";

type LogoProps = {
  variant?: "full" | "mark";
  size?: number;
  showWordmark?: boolean;
  className?: string;
};

// Remove only the supplied mark's flat background RGB; retain foreground pixels.
const backgroundChannel = (value: number) =>
  Array.from({ length: 256 }, (_, i) => (i === value ? 1 : 0)).join(" ");

// All mascot rendering uses this component; artwork is never cropped or restyled.
export function Logo({
  variant = "mark",
  size = variant === "full" ? 400 : 36,
  showWordmark = true,
  className,
}: LogoProps) {
  const [failed, setFailed] = useState(false);
  const backgroundFilter = `mark-background-${useId().replace(/:/g, "")}`;
  return (
    <span className={cn("brand-logo", `brand-logo-${variant}`, className)}>
      {variant === "mark" && (
        <svg width="0" height="0" aria-hidden="true" className="absolute">
          <defs>
            <filter id={backgroundFilter} colorInterpolationFilters="sRGB">
              <feComponentTransfer in="SourceGraphic" result="channels">
                <feFuncR type="discrete" tableValues={backgroundChannel(228)} />
                <feFuncG type="discrete" tableValues={backgroundChannel(234)} />
                <feFuncB type="discrete" tableValues={backgroundChannel(253)} />
              </feComponentTransfer>
              <feColorMatrix
                in="channels"
                values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0"
                result="red"
              />
              <feColorMatrix
                in="channels"
                values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0"
                result="green"
              />
              <feColorMatrix
                in="channels"
                values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0"
                result="blue"
              />
              <feComposite
                in="red"
                in2="green"
                operator="in"
                result="redGreen"
              />
              <feComposite
                in="redGreen"
                in2="blue"
                operator="in"
                result="background"
              />
              <feComposite in="SourceGraphic" in2="background" operator="out" />
            </filter>
          </defs>
        </svg>
      )}
      {failed ? (
        <span className="brand-fallback">
          <BookOpenText aria-hidden="true" />
          <span role="status">Mascot artwork unavailable</span>
        </span>
      ) : (
        <img
          className="brand-mascot"
          src={
            variant === "full" ? "/brand/mascot.png" : "/brand/mascot-mark.png"
          }
          alt={brand.mascotAlt}
          style={{
            height: size,
            width: variant === "mark" ? size : "auto",
            filter:
              variant === "mark" ? `url(#${backgroundFilter})` : undefined,
          }}
          onError={() => setFailed(true)}
          decoding="async"
        />
      )}
      {showWordmark && (
        <span className="brand-wordmark">
          {brand.productName.slice(0, -brand.highlightedWord.length)}
          <span>{brand.highlightedWord}</span>
        </span>
      )}
    </span>
  );
}
